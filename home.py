import re

from firebase_admin import firestore
from nicegui import app, ui
from bookings import create_booking, is_subscription_active
from firebase_config import db, resolve_worker_avatar

TRADE_BANNERS = {
    "electrician": ("bolt", "from-amber-500/25 via-sky-500/15 to-slate-900", "text-amber-300"),
    "ac technician": ("ac_unit", "from-cyan-500/25 via-blue-500/15 to-slate-900", "text-cyan-300"),
    "painter": ("format_paint", "from-violet-500/25 via-indigo-500/15 to-slate-900", "text-violet-300"),
    "maid": ("cleaning_services", "from-emerald-500/25 via-teal-500/15 to-slate-900", "text-emerald-300"),
}


def _normalize_service(raw: str) -> str:
    cleaned = (raw or "Electrician").strip()
    if cleaned.lower() == "ac technician":
        return "AC Technician"
    return cleaned.title()


def _clean_text(text: str) -> str:
    text = re.sub(r"\S+@\S+\.\S+", "", text or "")        # email hatao
    text = re.sub(r"\+?\d(?:[\s\-()]*\d){8,}", "", text)  # phone number hatao
    return text.strip()


def fetch_workers() -> list[dict]:
    docs = db.collection("worker_profiles").stream()
    items = []
    for d in docs:
        data = d.to_dict() or {}
        location = data.get("location") or data.get("area") or data.get("city") or "Karachi"
        price = data.get("base_price") if data.get("base_price") is not None else data.get("rate", 1000)
        service = _normalize_service(data.get("service_type") or data.get("category"))
        if service.lower() not in TRADE_BANNERS:
            continue
        items.append({
            "uid": data.get("uid", d.id),
            "service": service,
            "name": data.get("name", "Worker"),
            "description": _clean_text(data.get("description", "")),
            "photo_url": resolve_worker_avatar(service, data.get("photo_url", "")),
            "location": location,
            "city": data.get("city") or location,
            "price": float(price),
            "rating": float(data.get("rating", 4.8)),
            "reviews_count": int(data.get("reviews_count", 0)),
            "is_pro": is_subscription_active(data),
        })
    return items


def stars_text(rating: float) -> str:
    filled = max(0, min(5, int(round(float(rating or 0)))))
    return "★" * filled + "☆" * (5 - filled)


def render_home(on_open_auth=None, on_booking_created=None):
    state = app.storage.user
    active_worker = {"data": None}
    worker_cache = {"items": None}

    detail_dialog = ui.dialog().props("maximized")
    with detail_dialog, ui.column().classes("w-full h-full bg-[#070d19] text-white overflow-y-auto"):
        with ui.row().classes(
            "w-full items-center justify-between px-4 sm:px-8 py-4 "
            "bg-[#0f172a] border-b border-slate-800 sticky top-0 z-20"
        ):
            ui.button("Back to Providers", icon="arrow_back", on_click=detail_dialog.close).props(
                "flat color=grey-2"
            )
            ui.label("Worker Details & Booking").classes("text-sm sm:text-base font-bold text-white")
            ui.label("0 Fee for Customers").classes(
                "text-xs font-semibold px-3 py-1 rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
            )

        with ui.column().classes("w-full max-w-3xl mx-auto px-4 sm:px-6 py-6 gap-4"):
            with ui.card().classes("w-full bg-[#0f172a] border border-slate-800 rounded-2xl p-5 sm:p-6 gap-4"):
                d_avatar = ui.image("").props("fit=contain").classes(
                    "w-full h-64 sm:h-80 rounded-2xl bg-slate-900 border border-slate-700"
                )

                with ui.row().classes("w-full items-start justify-between gap-3 flex-wrap"):
                    with ui.column().classes("gap-0.5"):
                        with ui.row().classes("items-center gap-2"):
                            d_service = ui.label().classes(
                                "text-xs font-bold uppercase tracking-wider text-sky-400"
                            )
                            d_pro_badge = ui.label("VERIFIED PRO").classes(
                                "text-[10px] font-bold px-2 py-0.5 rounded-full "
                                "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
                            )
                        d_name = ui.label().classes("text-2xl font-extrabold text-white leading-tight")
                        d_city = ui.label().classes("text-sm text-slate-300")
                    d_fav_btn = ui.button("Save Favourite", icon="favorite_border").props("outline color=amber")

                with ui.row().classes(
                    "w-full items-center justify-between bg-slate-900/90 border border-slate-800 "
                    "rounded-xl px-4 py-3 flex-wrap gap-3"
                ):
                    with ui.column().classes("gap-0.5"):
                        ui.label("Per Visit Rate").classes("text-xs text-slate-400")
                        d_price = ui.label().classes("text-emerald-400 font-extrabold text-xl")
                    with ui.column().classes("items-end gap-0.5"):
                        d_stars = ui.label().classes("text-amber-400 text-sm")
                        d_reviews = ui.label().classes("text-xs text-slate-300")

                with ui.column().classes("w-full gap-1"):
                    ui.label("Kaam ke baare mein").classes("text-xs font-bold uppercase text-sky-400")
                    d_desc = ui.label().classes("text-sm text-slate-200 whitespace-pre-wrap break-words")

                d_date_input = ui.input("Preferred Date (Optional)", placeholder="e.g. Tomorrow, 4 PM").props(
                    "dark outlined dense"
                ).classes("w-full")
                d_note_input = ui.textarea(
                    "Work Details / Address Note",
                    placeholder="Describe the issue (e.g. AC servicing, circuit breaker check)...",
                ).props("dark outlined dense rows=3").classes("w-full")

                ui.label("No upfront fee for customers — pay the worker directly after service.").classes(
                    "text-xs text-slate-300"
                )

                d_book_btn = ui.button("Book Visit", icon="event_available").props("unelevated").classes(
                    "w-full rounded-xl py-3 font-bold text-base "
                    "bg-gradient-to-r from-sky-500 to-indigo-600 text-white min-h-[48px]"
                )

    with ui.column().classes("w-full max-w-7xl mx-auto px-4 sm:px-6 py-5 gap-4"):
        summary_row = ui.row().classes("w-full items-center justify-between gap-2 flex-wrap")
        grid_container = ui.element("div").classes(
            "w-full grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4"
        )

    def _toggle_fav_for_worker(worker_id: str):
        favs = set(state.get("favourites") or [])
        uid = state.get("uid")
        if not uid:
            ui.notify("Favourites save karne ke liye pehle Login karein.", type="warning")
            if on_open_auth:
                on_open_auth()
            return

        if worker_id in favs:
            favs.remove(worker_id)
            db.collection("users").document(uid).set(
                {"favourites": firestore.ArrayRemove([worker_id])},
                merge=True,
            )
            ui.notify("Removed from favourites")
        else:
            favs.add(worker_id)
            db.collection("users").document(uid).set(
                {"favourites": firestore.ArrayUnion([worker_id])},
                merge=True,
            )
            ui.notify("Added to favourites", type="positive")

        state["favourites"] = list(favs)
        _sync_fav_button(worker_id)
        refresh_grid(force_fetch=False)

    def refresh_grid(force_fetch: bool = False):
        summary_row.clear()
        grid_container.clear()

        with grid_container:
            with ui.card().classes("col-span-full p-6 bg-[#0f172a] border border-slate-800 rounded-2xl"):
                ui.label("Loading service providers...").classes("text-sm text-slate-300")

        if force_fetch or worker_cache["items"] is None:
            worker_cache["items"] = fetch_workers()
        workers = list(worker_cache["items"])
        grid_container.clear()

        q = (state.get("search") or "").strip().lower()
        cat = state.get("category") or "All"
        loc = (state.get("location") or "").strip()
        sort = state.get("sort") or "default"
        favs = set(state.get("favourites") or [])

        filtered = []
        for w in workers:
            if cat != "All" and w["service"].lower() != cat.lower():
                continue
            if loc and loc != "All":
                loc_l = loc.lower()
                w_loc_l = (w["location"] or "").lower()
                w_city_l = (w["city"] or "").lower()
                if loc_l not in w_loc_l and loc_l not in w_city_l and w_loc_l not in loc_l:
                    continue
            if state.get("only_favs") and w["uid"] not in favs:
                continue
            if q and q not in f"{w['service']} {w['name']} {w['location']} {w['city']} {w['price']}".lower():
                continue
            filtered.append(w)

        if sort in ("price_asc", "rate_low"):
            filtered.sort(key=lambda x: (not x["is_pro"], x["price"]))
        elif sort in ("price_desc", "rate_high"):
            filtered.sort(key=lambda x: (not x["is_pro"], -x["price"]))
        elif sort in ("rating_desc", "rating_high"):
            filtered.sort(key=lambda x: (not x["is_pro"], -x["rating"]))
        else:
            filtered.sort(key=lambda x: (not x["is_pro"], -x["rating"], x["price"]))

        with summary_row:
            ui.label(f"{len(filtered)} service providers available").classes("text-sm font-semibold text-slate-200")
            chips = []
            if cat != "All":
                chips.append(cat)
            if loc and loc != "All":
                chips.append(loc)
            if state.get("only_favs"):
                chips.append("Favourites")
            if q:
                chips.append(f'"{q}"')
            if chips:
                with ui.row().classes("items-center gap-1.5 flex-wrap"):
                    for chip in chips:
                        ui.label(chip).classes(
                            "text-[11px] font-semibold px-2.5 py-1 rounded-full "
                            "bg-sky-500/15 text-sky-300 border border-sky-500/30"
                        )

        with grid_container:
            if not filtered:
                with ui.card().classes(
                    "col-span-full p-8 items-center text-center gap-3 bg-[#0f172a] border border-slate-800 rounded-2xl"
                ):
                    ui.icon("search_off", size="34px").classes("text-slate-400")
                    ui.label("Koi worker nahi mila.").classes("text-slate-200 font-semibold")
                    ui.button(
                        "Reset Filters",
                        on_click=lambda: (
                            state.update(
                                {"search": "", "category": "All", "location": "", "sort": "default", "only_favs": False}
                            ),
                            refresh_grid(force_fetch=False),
                        ),
                    ).props("outline color=sky")
                return

            for w in filtered:
                is_fav = w["uid"] in favs
                _, grad_cls, _ = TRADE_BANNERS.get(
                    w["service"].lower(),
                    ("bolt", "from-sky-500/25 via-indigo-500/15 to-slate-900", "text-sky-300"),
                )
                with ui.card().classes(
                    "cursor-pointer overflow-hidden p-0 gap-0 bg-[#0f172a] border border-slate-800 "
                    "hover:border-sky-500/50 rounded-2xl transition-all"
                ).on("click", lambda _, item=w: open_worker_card(item)):
                    with ui.element("div").classes(
                        f"relative w-full h-40 bg-gradient-to-br {grad_cls} "
                        "flex items-center justify-center border-b border-slate-800/80 overflow-hidden"
                    ):
                        ui.image(w["photo_url"]).classes("w-full h-full object-cover")

                        ui.label(w["service"].upper()).classes(
                            "absolute top-2.5 left-2.5 text-[10px] font-bold tracking-wider "
                            "px-2.5 py-1 rounded-full bg-slate-950/80 text-sky-300 border border-slate-700"
                        )
                        if w["is_pro"]:
                            ui.label("PRO").classes(
                                "absolute bottom-2.5 left-2.5 text-[10px] font-extrabold tracking-wider "
                                "px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 border border-emerald-400/40"
                            )
                        heart_btn = ui.button(
                            icon="favorite" if is_fav else "favorite_border",
                        ).props("round dense unelevated").classes(
                            "absolute top-2 right-2 bg-slate-950/75 text-amber-400 min-w-[36px] min-h-[36px]"
                        )
                        # click.stop: heart dabane par card na khule
                        heart_btn.on("click.stop", lambda _, wid=w["uid"]: _toggle_fav_for_worker(wid))
                        heart_btn.tooltip("Toggle Favourite")

                    with ui.column().classes("w-full p-4 gap-2.5"):
                        with ui.row().classes("w-full items-center justify-between gap-2"):
                            ui.label(w["name"]).classes("font-bold text-base text-white truncate")
                            with ui.row().classes("items-center gap-1 shrink-0"):
                                ui.label(stars_text(w["rating"])).classes("text-amber-400 text-xs")
                                ui.label(f"{w['rating']:.1f} ({w['reviews_count']})").classes("text-xs text-slate-300")

                        with ui.row().classes("items-center gap-1 text-slate-300 text-xs"):
                            ui.icon("location_on", size="14px").classes("text-sky-400 shrink-0")
                            ui.label(w["location"]).classes("truncate")

                        ui.separator().classes("bg-slate-800")

                        with ui.row().classes("w-full items-center justify-between"):
                            with ui.row().classes("items-baseline gap-1"):
                                ui.label(f"Rs {int(w['price']):,}").classes("text-emerald-400 font-extrabold text-base")
                                ui.label("/ visit").classes("text-xs text-slate-400")
                            ui.label("Book Visit →").classes("text-xs font-semibold text-sky-400")

    def handle_book():
        worker = active_worker["data"]
        if not worker:
            return
        uid = state.get("uid")
        if not uid:
            ui.notify("Pehle Customer account se Login karein", type="warning")
            detail_dialog.close()
            if on_open_auth:
                on_open_auth()
            return
        try:
            create_booking(
                customer_uid=uid,
                worker_uid=worker["uid"],
                note=d_note_input.value or "",
                preferred_date=d_date_input.value or "",
            )
            ui.notify(
                f"{worker['name']} ki booking request bhej di gayi (Fee: Rs 0).",
                type="positive",
            )
            d_note_input.value = ""
            d_date_input.value = ""
            detail_dialog.close()
            if on_booking_created:
                on_booking_created()
        except PermissionError as err:
            ui.notify(str(err), type="negative")
        except Exception as err:
            ui.notify(f"Error: {err}", type="negative")

    def _sync_fav_button(worker_id: str):
        favs = set(state.get("favourites") or [])
        if worker_id in favs:
            d_fav_btn.set_text("Saved")
            d_fav_btn.props("icon=favorite unelevated color=amber", remove="outline")
        else:
            d_fav_btn.set_text("Save Favourite")
            d_fav_btn.props("icon=favorite_border outline color=amber", remove="unelevated")

    d_book_btn.on_click(handle_book)
    d_fav_btn.on_click(lambda: active_worker["data"] and _toggle_fav_for_worker(active_worker["data"]["uid"]))

    def open_worker_card(worker: dict):
        active_worker["data"] = worker
        d_avatar.set_source(worker["photo_url"])
        d_service.text = worker["service"]
        d_pro_badge.set_visibility(bool(worker.get("is_pro")))
        d_name.text = worker["name"]
        d_city.text = worker["location"]
        d_desc.text = worker.get("description") or "Worker ne abhi description nahi likhi."
        d_price.text = f"Rs {int(worker['price']):,} / visit"
        d_stars.text = stars_text(worker["rating"])
        d_reviews.text = f"{worker['rating']:.1f} ({worker['reviews_count']} reviews)"
        _sync_fav_button(worker["uid"])
        detail_dialog.open()

    refresh_grid(force_fetch=True)
    return lambda: refresh_grid(force_fetch=True)