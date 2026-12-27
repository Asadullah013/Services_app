import importlib.util
from pathlib import Path
from nicegui import app, ui
from auth import render_auth_dialog
from bookings import list_bookings_for_user, update_booking_status
from firebase_config import APP_STORAGE_SECRET, db
from header import render_header
from home import render_home

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
if ASSETS_DIR.exists():
    app.add_static_files("/assets", str(ASSETS_DIR))

# profile.py ko path se load karte hain, kyun ke "profile" Python ki built-in module ka naam bhi hai
_spec = importlib.util.spec_from_file_location("hc_profile_page", BASE_DIR / "profile.py")
_profile_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_profile_module)
render_profile_dialog = _profile_module.render_profile_dialog


@ui.page("/")
def index_page():
    ui.colors(
        primary="#0ea5e9",
        secondary="#6366f1",
        accent="#f59e0b",
        dark="#070d19",
    )
    ui.dark_mode().enable()
    ui.add_head_html("""
    <style>
      html, body {
        background-color: #070d19 !important;
        color: #f8fafc !important;
        overflow-x: hidden;
      }
      .q-page {
        padding-bottom: 84px !important;
      }
      @media (min-width: 768px) {
        .q-page {
          padding-bottom: 24px !important;
        }
      }
      /* Bookings aur Profile header aur footer ke darmiyan khulte hain */
      .hc-page .q-dialog__inner {
        top: var(--hc-top, 60px) !important;
        bottom: var(--hc-bottom, 0px) !important;
      }
      .hc-page .q-dialog__inner > div {
        overflow-y: auto;
        flex-wrap: nowrap;
        justify-content: safe flex-start;
      }
      .hc-page .q-dialog__inner > div > * {
        flex-shrink: 0;
      }
    </style>
    <script>
      setInterval(() => {
        for (const [name, selector] of [['--hc-top', '.q-header'], ['--hc-bottom', '.q-footer']]) {
          const el = document.querySelector(selector);
          document.documentElement.style.setProperty(name, (el ? el.offsetHeight : 0) + 'px');
        }
      }, 200);
    </script>
    """)

    state = app.storage.user
    refresh_home_ref = {"fn": None}

    bookings_dialog = ui.dialog().props("maximized")
    bookings_container_ref = {"el": None}

    def render_bookings_content():
        container = bookings_container_ref["el"]
        if container is None:
            return
        container.clear()
        uid = state.get("uid")
        role = state.get("role") or "customer"
        with container:
            if not uid:
                with ui.card().classes("p-6 bg-[#0f172a] border border-slate-800 rounded-2xl gap-3"):
                    ui.label("Bookings dekhne ke liye pehle Login karein.").classes("text-slate-200")
                    ui.button("Login / Sign Up", on_click=lambda: show_auth()).props(
                        "unelevated color=sky"
                    )
                return

            items = list_bookings_for_user(uid, role)
            if not items:
                with ui.card().classes("p-6 bg-[#0f172a] border border-slate-800 rounded-2xl"):
                    ui.label("Abhi koi booking maujood nahi hai.").classes("text-slate-300")
                return

            for b in items:
                status = (b.get("status") or "pending").lower()
                bid = b.get("booking_id")
                with ui.card().classes(
                    "w-full p-4 bg-[#0f172a] border border-slate-800 rounded-2xl gap-2"
                ):
                    with ui.row().classes("w-full items-center justify-between gap-2 flex-wrap"):
                        title = (
                            f"Customer: {b.get('customer_name', 'Customer')}"
                            if role == "worker"
                            else f"{b.get('worker_name', 'Worker')} ({b.get('service_type', '')})"
                        )
                        ui.label(title).classes("font-bold text-white text-base")
                        ui.label(status.upper()).classes(
                            "text-xs font-bold px-2.5 py-0.5 rounded-full "
                            "bg-sky-500/15 text-sky-300 border border-sky-500/30"
                        )

                    if b.get("preferred_date"):
                        ui.label(f"Preferred Time: {b['preferred_date']}").classes("text-xs text-slate-300")
                    if b.get("note"):
                        ui.label(f"Note: {b['note']}").classes("text-xs text-slate-400")
                    ui.label(f"Rate: Rs {int(float(b.get('price') or 0)):,} | Customer Fee: Rs 0").classes(
                        "text-xs text-emerald-400 font-semibold"
                    )

                    if role == "worker" and status == "pending":
                        with ui.row().classes("gap-2 pt-1"):
                            ui.button(
                                "Accept",
                                on_click=lambda _, i=bid: (
                                    update_booking_status(i, "accepted"),
                                    render_bookings_content(),
                                ),
                            ).props("unelevated dense color=emerald")
                            ui.button(
                                "Cancel",
                                on_click=lambda _, i=bid: (
                                    update_booking_status(i, "cancelled"),
                                    render_bookings_content(),
                                ),
                            ).props("outline dense color=red")
                    elif status in ("pending", "accepted"):
                        ui.button(
                            "Cancel Booking",
                            on_click=lambda _, i=bid: (
                                update_booking_status(i, "cancelled"),
                                render_bookings_content(),
                            ),
                        ).props("outline dense color=red")

    with bookings_dialog, ui.column().classes("w-full h-full bg-[#070d19] text-white overflow-y-auto"):
        with ui.row().classes(
            "w-full items-center justify-between px-4 sm:px-8 py-4 "
            "bg-[#0f172a] border-b border-slate-800 sticky top-0 z-20"
        ):
            ui.button("Back", icon="arrow_back", on_click=bookings_dialog.close).props("flat color=grey-2")
            ui.label("My Bookings").classes("text-base font-bold text-white")
            ui.element("div").classes("w-16")
        with ui.column().classes("w-full max-w-3xl mx-auto px-4 sm:px-6 py-6 gap-3") as b_col:
            bookings_container_ref["el"] = b_col

    def open_bookings():
        render_bookings_content()
        bookings_dialog.open()

    def on_auth_success():
        uid = state.get("uid")
        if uid:
            snap = db.collection("users").document(uid).get()
            if snap.exists:
                data = snap.to_dict() or {}
                state["name"] = data.get("name") or state.get("name")
                state["role"] = data.get("role") or state.get("role")
                state["favourites"] = data.get("favourites") or []
        # Page reload, taake header mein naam aur Logout nazar aaye
        ui.navigate.reload()

    open_auth = render_auth_dialog(on_success=on_auth_success)

    pages = []  # wo screens jin par navigation nazar aati hai

    def close_pages():
        for page in pages:
            page.close()

    def show_auth():
        close_pages()
        open_auth.open()

    def show_bookings():
        close_pages()
        open_bookings()

    def show_profile():
        close_pages()
        profile_dialog.open_tab("account")

    def logout():
        for k in ("uid", "email", "name", "role", "favourites", "only_favs"):
            state.pop(k, None)
        ui.notify("Logged out")
        ui.navigate.reload()

    def unread_count():
        uid = state.get("uid")
        role = state.get("role") or "customer"
        if not uid:
            return 0
        try:
            items = list_bookings_for_user(uid, role)
            return sum(1 for x in items if (x.get("status") or "").lower() == "pending")
        except Exception:
            return 0

    def refresh_home():
        if refresh_home_ref["fn"]:
            refresh_home_ref["fn"]()

    def go_home():
        # Home, search, location ya filter use ho to home par wapas aayein
        close_pages()
        refresh_home()

    def on_profile_update():
        refresh_home()
        if not state.get("uid"):
            ui.navigate.reload()

    profile_dialog = render_profile_dialog(on_update=on_profile_update)

    render_header(
        on_home=go_home,
        on_bookings=show_bookings,
        on_profile=show_profile,
        on_open_auth=show_auth,
        on_logout=logout,
        on_filter_change=go_home,
        unread_count_getter=unread_count,
    )

    with ui.column().classes("w-full gap-0"):
        refresh_home_ref["fn"] = render_home(
            on_open_auth=show_auth,
            on_booking_created=show_bookings,
        )

    # Sirf Bookings aur Profile par navigation dikhani hai
    pages.extend([bookings_dialog, profile_dialog])
    for page in pages:
        page.classes("hc-page").props("seamless")


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(
        title="HomeCare — Local Services Marketplace",
        host="0.0.0.0",
        port=8080,
        storage_secret=APP_STORAGE_SECRET,
        reload=False,
    )