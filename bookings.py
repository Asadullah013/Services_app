from datetime import datetime, timedelta, timezone
from firebase_admin import firestore
from firebase_config import DEFAULT_SUBSCRIPTION_DAYS, MONTHLY_SUBSCRIPTION_PRICE_PKR, db


def _parse_dt(value) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        try:
            dt = datetime.fromisoformat(str(value))
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def is_subscription_active(worker_doc: dict) -> bool:
    if not worker_doc.get("is_subscribed"):
        return False
    expires_at = _parse_dt(worker_doc.get("subscription_expires_at"))
    if not expires_at:
        return False
    return expires_at > datetime.now(timezone.utc)


def subscription_days_left(worker_doc: dict) -> int:
    expires_at = _parse_dt(worker_doc.get("subscription_expires_at"))
    if not expires_at:
        return 0
    delta = expires_at - datetime.now(timezone.utc)
    return max(0, int(delta.total_seconds() // 86400))


def _month_start_iso() -> str:
    now = datetime.now(timezone.utc)
    return datetime(now.year, now.month, 1, tzinfo=timezone.utc).isoformat()


@firestore.transactional
def _create_booking_tx(
    transaction,
    customer_uid: str,
    worker_uid: str,
    note: str = "",
    preferred_date: str = "",
) -> dict:
    customer_ref = db.collection("users").document(customer_uid)
    worker_ref = db.collection("worker_profiles").document(worker_uid)

    customer_snap = customer_ref.get(transaction=transaction)
    worker_snap = worker_ref.get(transaction=transaction)

    if not customer_snap.exists:
        raise LookupError("Customer not found")
    if not worker_snap.exists:
        raise LookupError("Worker not found")

    customer_data = customer_snap.to_dict() or {}
    worker_data = worker_snap.to_dict() or {}
    subscribed = is_subscription_active(worker_data)

    if not subscribed:
        month_start = _month_start_iso()
        existing_query = (
            db.collection("bookings")
            .where("worker_uid", "==", worker_uid)
            .where("created_at", ">=", month_start)
        )
        active_month_bookings = [
            b.to_dict()
            for b in existing_query.stream(transaction=transaction)
            if (b.to_dict() or {}).get("status") != "cancelled"
        ]
        if len(active_month_bookings) >= 1:
            raise PermissionError(
                "Is worker ka is mahine ka 1 free booking quota poora ho chuka hai. Unlimited bookings ke liye monthly subscription zaroori hai."
            )

    booking_ref = db.collection("bookings").document()
    booking_payload = {
        "booking_id": booking_ref.id,
        "customer_uid": customer_uid,
        "customer_name": customer_data.get("name", "Customer"),
        "worker_uid": worker_uid,
        "worker_name": worker_data.get("name", "Worker"),
        "service_type": worker_data.get("service_type", ""),
        "price": worker_data.get("base_price", 0),
        "customer_fee": 0,
        "preferred_date": preferred_date.strip(),
        "note": note.strip(),
        "status": "pending",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    transaction.set(booking_ref, booking_payload)
    return booking_payload


def create_booking(
    customer_uid: str,
    worker_uid: str,
    note: str = "",
    preferred_date: str = "",
) -> dict:
    tx = db.transaction()
    return _create_booking_tx(tx, customer_uid, worker_uid, note, preferred_date)


def list_bookings_for_user(uid: str, role: str) -> list[dict]:
    field = "worker_uid" if role == "worker" else "customer_uid"
    docs = db.collection("bookings").where(field, "==", uid).stream()
    items = []
    for d in docs:
        row = d.to_dict() or {}
        row.setdefault("booking_id", d.id)
        items.append(row)
    items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return items


def update_booking_status(booking_id: str, status: str):
    if status not in ("pending", "accepted", "completed", "cancelled"):
        raise ValueError("Invalid booking status")
    db.collection("bookings").document(booking_id).update(
        {
            "status": status,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
    )


def submit_subscription_renewal(
    worker_uid: str,
    payment_method: str,
    transaction_ref: str,
    days: int | None = None,
) -> dict:
    ref_clean = (transaction_ref or "").strip()
    if len(ref_clean) < 4:
        raise ValueError("Valid payment reference / Transaction ID darj karein.")

    duration = int(days or DEFAULT_SUBSCRIPTION_DAYS or 30)
    now_utc = datetime.now(timezone.utc)
    worker_ref = db.collection("worker_profiles").document(worker_uid)
    snap = worker_ref.get()
    current_data = snap.to_dict() or {}
    current_exp = _parse_dt(current_data.get("subscription_expires_at"))

    base_time = current_exp if (current_exp and current_exp > now_utc) else now_utc
    new_expires = base_time + timedelta(days=duration)

    payment_doc = {
        "worker_uid": worker_uid,
        "method": payment_method,
        "transaction_ref": ref_clean,
        "amount_pkr": MONTHLY_SUBSCRIPTION_PRICE_PKR,
        "days_added": duration,
        "status": "verified_demo",
        "created_at": now_utc.isoformat(),
    }
    db.collection("subscription_payments").add(payment_doc)

    worker_ref.set(
        {
            "is_subscribed": True,
            "subscription_expires_at": new_expires.isoformat(),
            "last_payment_method": payment_method,
            "last_payment_ref": ref_clean,
            "subscription_updated_at": now_utc.isoformat(),
        },
        merge=True,
    )
    return {"expires_at": new_expires.isoformat(), "days_added": duration}