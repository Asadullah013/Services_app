from nicegui import app, ui
from bookings import (
    is_subscription_active,
    list_bookings_for_user,
    submit_subscription_renewal,
    subscription_days_left,
    update_booking_status,
)
from firebase_config import (
    DEFAULT_SUBSCRIPTION_DAYS,
    MONTHLY_SUBSCRIPTION_PRICE_PKR,
    db,
    resolve_worker_avatar,
)


def render_profile_dialog(on_update, initial_tab: str = "account"):
    dialog = ui.dialog().props("maximized")
    tab_state = {"name": initial_tab}

    with dialog, ui.column().classes("w-full h-full bg-[#070d19] text-white overflow-y-auto"):
        with ui.row().classes(
            "w-full items-center justify-between px-4 sm:px-8 py-4 "
            "bg-[#0f172a] border-b border-slate-800 sticky top-0 z-20"
        ):
            ui.button("Back to Home", icon="arrow_back", on_click=dialog.close).props("flat color=grey-2")
            ui.label("Account & Bookings").classes("text-base font-bold text-white")
            ui.button("Logout", icon="logout", on_click=lambda: logout()).props("flat dense color=negative")

        card_wrap = ui.column().classes("w-full max-w-3xl mx-auto px-4 sm:px-6 py-6 gap-4")

    def open_tab(tab_name: str):
        tab_state["name"] = tab_name
        dialog.open()

    def logout():
        for key in ("uid", "email", "name", "role", "favourites", "only_favs"):
            app.storage.user.pop(key, None)
        app.storage.user["uid"] = None
        app.storage.user["role"] = "customer"
        app.storage.user["favourites"] = []
        app.storage.user["only_favs"] = False
        dialog.close()
        ui.notify("Logged out successfully", type="info")
        if on_update:
            on_update()

    def populate():
        card_wrap.clear()
        uid = app.storage.user.get("uid")
        if not uid:
            with card_wrap:
                with ui.card().classes("w-full bg-[#0f172a] border border-slate-800 rounded-2xl p-6 gap-3"):
                    ui.label("Please log in to view your profile and bookings.").classes("text-slate-200")
            return

        user_data = db.collection("users").document(uid).get().to_dict() or {}
        role = user_data.get("role") or app.storage.user.get("role") or "customer"
        app.storage.user["role"] = role
        if "favourites" in user_data:
            app.storage.user["favourites"] = list(user_data.get("favourites") or [])

        name = user_data.get("name", app.storage.user.get("name", ""))
        initials = "".join(p[0] for p in name.split()[:2]).upper() or "U"

        with card_wrap:
            with ui.card().classes("w-full bg-[#0f172a] border border-slate-800 rounded-2xl p-5 gap-4"):
                with ui.row().classes("w-full items-center justify-between flex-wrap gap-3"):
                    with ui.row().classes("items-center gap-3"):
                        head_img = None
                        if role == "worker":
                            w = db.collection("worker_profiles").document(uid).get().to_dict() or {}
                            head_img = ui.image(
                                resolve_worker_avatar(w.get("service_type", ""), w.get("photo_url", ""))
                            ).classes("w-20 h-20 rounded-full border-2 border-sky-500 shrink-0")
                        else:
                            ui.label(initials).classes(
                                "w-12 h-12 rounded-2xl bg-gradient-to-br from-sky-500 to-indigo-600 "
                                "flex items-center justify-center font-extrabold text-base text-white"
                            )
                        with ui.column().classes("gap-0.5"):
                            ui.label(name or "My Profile").classes("text-xl font-bold text-white")
                            ui.label(role.upper()).classes(
                                "text-[10px] font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full "
                                "bg-sky-500/15 text-sky-300 border border-sky-500/25 w-fit"
                            )

                with ui.tabs().props("dark active-color=sky indicator-color=sky").classes("w-full") as tabs:
                    t_account = ui.tab("account", label="Account & Plan")
                    t_bookings = ui.tab("bookings", label="Bookings")

                with ui.tab_panels(tabs, value=tab_state["name"]).classes("w-full bg-transparent p-0"):
                    with ui.tab_panel(t_account).classes("p-0 pt-3 gap-4"):
                        if role == "worker":
                            w_ref = db.collection("worker_profiles").document(uid)
                            w_data = w_ref.get().to_dict() or {}
                            service_type = w_data.get("service_type", "Electrician")
                            custom_photo = w_data.get("photo_url", "")
                            preview_src = resolve_worker_avatar(service_type, custom_photo)
                            sub_active = is_subscription_active(w_data)
                            days_left = subscription_days_left(w_data)
                            exp_raw = (w_data.get("subscription_expires_at") or "")[:10]

                            # Profile Photo / Default Avatar Card
                            with ui.card().classes("w-full bg-slate-900/90 border border-slate-800 rounded-xl p-4 gap-3"):
                                ui.label("Profile Photo (Optional)").classes("font-bold text-white")
                                with ui.column().classes("w-full gap-3"):
                                    avatar_preview = ui.image(preview_src).props("fit=contain").classes(
                                        "w-full h-64 sm:h-80 rounded-2xl border border-slate-700 bg-slate-950"
                                    )
                                    with ui.column().classes("w-full gap-2"):
                                        photo_input = ui.input(
                                            "Photo URL (leave empty for default trade avatar)",
                                            value=custom_photo,
                                            placeholder="https://...",
                                        ).props("dark outlined dense clearable").classes("w-full")
                                        with ui.row().classes("gap-2 flex-wrap"):
                                            def save_photo():
                                                url_val = (photo_input.value or "").strip()
                                                w_ref.update({"photo_url": url_val})
                                                avatar_preview.set_source(resolve_worker_avatar(service_type, url_val))
                                                head_img.set_source(resolve_worker_avatar(service_type, url_val))
                                                ui.notify("Profile photo updated!", type="positive")
                                                if on_update:
                                                    on_update()

                                            def use_default_avatar():
                                                photo_input.value = ""
                                                w_ref.update({"photo_url": ""})
                                                avatar_preview.set_source(resolve_worker_avatar(service_type, ""))
                                                head_img.set_source(resolve_worker_avatar(service_type, ""))
                                                ui.notify(f"Default {service_type} avatar applied!", type="info")
                                                if on_update:
                                                    on_update()

                                            ui.button("Save Photo", icon="photo_camera", on_click=save_photo).props(
                                                "dense unelevated color=sky"
                                            )
                                            ui.button("Use Default Avatar", icon="restart_alt", on_click=use_default_avatar).props(
                                                "dense outline color=grey-4"
                                            )

                            with ui.card().classes("w-full bg-slate-900/90 border border-slate-800 rounded-xl p-4 gap-3"):
                                with ui.row().classes("w-full items-center justify-between"):
                                    ui.label("Monthly Worker Subscription").classes("font-bold text-white")
                                    ui.label("PRO ACTIVE" if sub_active else "EXPIRED / FREE").classes(
                                        "text-[11px] font-bold px-2.5 py-0.5 rounded-full "
                                        + (
                                            "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
                                            if sub_active
                                            else "bg-amber-500/15 text-amber-300 border border-amber-500/30"
                                        )
                                    )
                                ui.label(
                                    f"Rs {MONTHLY_SUBSCRIPTION_PRICE_PKR:,} / {DEFAULT_SUBSCRIPTION_DAYS} days • "
                                    + (f"{days_left} days left (Expires: {exp_raw})" if sub_active else "Unlimited bookings locked after 1 free monthly job")
                                ).classes("text-xs text-slate-300")

                                method_select = ui.select(
                                    options=["JazzCash", "Easypaisa", "Raast / Bank Transfer"],
                                    value=w_data.get("last_payment_method") or "JazzCash",
                                    label="Payment Method",
                                ).props("dark outlined dense").classes("w-full")

                                ref_input = ui.input(
                                    "Transaction ID / Payment Reference",
                                    placeholder="e.g. TRX-984321",
                                    value=w_data.get("last_payment_ref") or "",
                                ).props("dark outlined dense").classes("w-full")

                                def renew_subscription():
                                    try:
                                        res = submit_subscription_renewal(
                                            worker_uid=uid,
                                            payment_method=method_select.value or "JazzCash",
                                            transaction_ref=ref_input.value or "",
                                        )
                                        ui.notify(
                                            f"Subscription renewed till {res['expires_at'][:10]}!",
                                            type="positive",
                                        )
                                        populate()
                                        if on_update:
                                            on_update()
                                    except Exception as exc:
                                        ui.notify(str(exc), type="negative")

                                ui.button(
                                    "Renew / Activate Monthly Plan" if sub_active else "Buy Monthly Subscription",
                                    icon="workspace_premium",
                                    on_click=renew_subscription,
                                ).props("unelevated").classes(
                                    "w-full rounded-xl py-2.5 font-semibold "
                                    "bg-gradient-to-r from-sky-500 to-indigo-600 text-white min-h-[44px]"
                                )

                            desc_input = ui.textarea(
                                "Apne kaam ke baare mein likhein",
                                value=w_data.get("description", ""),
                                placeholder="e.g. 5 saal ka tajurba, AC installation aur repair...",
                            ).props("dark outlined autogrow counter maxlength=500").classes("w-full mt-2")

                            rate_input = ui.number(
                                "Rate per visit (Rs)",
                                value=w_data.get("base_price", w_data.get("rate", 1000)),
                                min=0,
                                step=100,
                            ).props("dark outlined dense").classes("w-full")

                            def save_details():
                                w_ref.update({
                                    "description": (desc_input.value or "").strip()[:500],
                                    "base_price": float(rate_input.value or 1000),
                                })
                                ui.notify("Details save ho gayi!", type="positive")
                                if on_update:
                                    on_update()

                            ui.button("Save Details", icon="save", on_click=save_details).props(
                                "outline color=sky"
                            ).classes("w-full rounded-xl py-2 font-semibold min-h-[44px]")
                        else:
                            ui.label(f"Email: {user_data.get('email', app.storage.user.get('email', ''))}").classes(
                                "text-sm text-slate-300"
                            )
                            ui.label("Customer booking fee is always Rs 0.").classes("text-sm text-emerald-300")

                    with ui.tab_panel(t_bookings).classes("p-0 pt-3 gap-3"):
                        bookings = list_bookings_for_user(uid, role)
                        if not bookings:
                            ui.label("Abhi koi booking record nahi hai.").classes("text-sm text-slate-400")
                        else:
                            for b in bookings:
                                bid = b.get("booking_id", "")
                                status = b.get("status", "pending")
                                with ui.card().classes(
                                    "w-full bg-slate-900/90 border border-slate-800 rounded-xl p-4 gap-2"
                                ):
                                    with ui.row().classes("w-full items-center justify-between"):
                                        ui.label(
                                            f"{b.get('service_type', 'Service')} • Rs {int(float(b.get('price', 0))):,}"
                                        ).classes("font-bold text-white")
                                        ui.label(status.upper()).classes(
                                            "text-[10px] font-bold px-2 py-0.5 rounded-full "
                                            "bg-sky-500/15 text-sky-300 border border-sky-500/30"
                                        )
                                    peer_label = (
                                        f"Customer: {b.get('customer_name', b.get('customer_uid', ''))}"
                                        if role == "worker"
                                        else f"Worker: {b.get('worker_name', b.get('worker_uid', ''))}"
                                    )
                                    ui.label(peer_label).classes("text-xs text-slate-300")
                                    if b.get("preferred_date"):
                                        ui.label(f"Preferred: {b['preferred_date']}").classes("text-xs text-slate-400")
                                    if b.get("note"):
                                        ui.label(f"Note: {b['note']}").classes("text-xs text-slate-400")

                                    with ui.row().classes("gap-2 pt-1"):
                                        if role == "worker" and status == "pending":
                                            ui.button(
                                                "Accept",
                                                on_click=lambda _, i=bid: (
                                                    update_booking_status(i, "accepted"),
                                                    ui.notify("Booking accepted", type="positive"),
                                                    populate(),
                                                ),
                                            ).props("dense unelevated color=positive")
                                        if status in ("pending", "accepted"):
                                            ui.button(
                                                "Cancel",
                                                on_click=lambda _, i=bid: (
                                                    update_booking_status(i, "cancelled"),
                                                    ui.notify("Booking cancelled", type="info"),
                                                    populate(),
                                                ),
                                            ).props("dense outline color=negative")

    dialog.on("show", populate)
    dialog.open_tab = open_tab
    return dialog