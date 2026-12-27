import json
import os
from pathlib import Path
from dotenv import load_dotenv
import firebase_admin
from firebase_admin import credentials, firestore

load_dotenv()

DEFAULT_SUBSCRIPTION_DAYS = int(os.getenv("DEFAULT_SUBSCRIPTION_DAYS", "30"))
MONTHLY_SUBSCRIPTION_PRICE_PKR = int(os.getenv("MONTHLY_SUBSCRIPTION_PRICE_PKR", "1500"))
APP_STORAGE_SECRET = os.getenv("APP_STORAGE_SECRET", "change-this-secret-key-2026")
SERVICES = ("electrician", "ac technician", "maid", "painter")
VALID_ROLES = ("customer", "worker")

ASSETS_DIR = Path(__file__).resolve().parent / "assets" / "avatars"

DEFAULT_TRADE_AVATARS = {
    "electrician": "/assets/avatars/electrician.jpg",
    "ac technician": "/assets/avatars/ac_tech.jpg",
    "maid": "/assets/avatars/maid.jpg",
    "painter": "/assets/avatars/painter.jpg",
}

_TRADE_FILE_STEMS = {
    "electrician": "electrician",
    "ac technician": "ac_tech",
    "maid": "maid",
    "painter": "painter",
}


def resolve_worker_avatar(service_type: str, photo_url: str = "") -> str:
    custom = (photo_url or "").strip()
    if custom:
        return custom

    key = (service_type or "electrician").strip().lower()
    stem = _TRADE_FILE_STEMS.get(key, "electrician")

    # Prefer JPEG formats first, then PNG as fallback
    for ext in (".jpg", ".jpeg", ".png"):
        candidate = ASSETS_DIR / f"{stem}{ext}"
        if candidate.exists():
            return f"/assets/avatars/{stem}{ext}"

    return DEFAULT_TRADE_AVATARS.get(key, "/assets/avatars/electrician.jpg")


def _build_credentials() -> credentials.Certificate:
    raw_json = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON", "").strip()
    if raw_json:
        parsed = json.loads(raw_json)
        if isinstance(parsed.get("private_key"), str):
            parsed["private_key"] = parsed["private_key"].replace("\\n", "\n")
        return credentials.Certificate(parsed)

    cred_path = os.getenv("FIREBASE_CREDENTIALS_PATH", "./serviceAccountKey.json").strip()
    if cred_path and os.path.exists(cred_path):
        return credentials.Certificate(cred_path)

    raise ValueError(
        "Firebase credentials missing. Set FIREBASE_SERVICE_ACCOUNT_JSON (recommended for Vercel) "
        "or FIREBASE_CREDENTIALS_PATH."
    )


def init_firestore():
    api_key = os.getenv("FIREBASE_WEB_API_KEY", "").strip()
    if not api_key:
        raise ValueError("FIREBASE_WEB_API_KEY is missing in environment variables.")

    if not firebase_admin._apps:
        cred = _build_credentials()
        firebase_admin.initialize_app(cred)

    return firestore.client(), api_key


db, FIREBASE_WEB_API_KEY = init_firestore()