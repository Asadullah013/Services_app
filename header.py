from nicegui import app, ui
from location_picker import render_location_autocomplete

CATEGORIES = ["All", "Electrician", "AC Technician", "Maid", "Painter"]
LOCATIONS = [
    "All",
    "Karachi",
    "Gulshan-e-Iqbal, Karachi",
    "Gulshan-e-Hadeed, Karachi Division",
    "DHA, Karachi",
    "Clifton, Karachi",
    "PECHS, Karachi",
    "North Nazimabad, Karachi",
    "Malir, Karachi",
    "Keamari District, Karachi Division",
    "Hyderabad",
    "Larkana",
    "Islamabad",
    "Lahore",
]
SORT_OPTIONS = {
    "default": "Recommended (Pro First)",
    "rating_desc": "Highest Rated",
    "price_asc": "Lowest Price",
    "price_desc": "Highest Price",
}

STYLES = """
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<style>
  body {
    font-family: 'Plus Jakarta Sans', system-ui, sans-serif !important;
    background-image: radial-gradient(900px 420px at 50% -80px, rgba(56,189,248,.14), transparent 70%);
    background-attachment: fixed;
  }
  .q-header, .q-footer {
    background: rgba(10,17,32,.82) !important;
    backdrop-filter: blur(16px);
  }
  .q-btn { text-transform: none !important; letter-spacing: 0; font-weight: 600; }
  .q-card { border-radius: 18px !important; box-shadow: 0 8px 24px rgba(0,0,0,.25) !important; }
  .q-field--outlined .q-field__control { border-radius: 14px !important; }
  .q-card.cursor-pointer {
    background: linear-gradient(180deg, #111c31, #0d1526) !important;
    transition: transform .2s ease, box-shadow .2s ease;
  }
  .q-card.cursor-pointer .h-40 { height: 11rem; }
  @media (hover: hover) {
    .q-card.cursor-pointer:hover {
      transform: translateY(-4px);
      box-shadow: 0 18px 40px rgba(14,165,233,.18) !important;
    }
  }

  /* Mobile: pehli line logo + location, doosri line search + filter */
  .hc-desktop-nav { display: none !important; }
  .hc-loc { margin-left: auto; max-width: 60%; }
  .hc-loc .q-btn__content { flex-wrap: nowrap; }
  .hc-loc .q-btn__content span.block {
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
  .hc-search { width: 100%; }

  @media (min-width: 768px) {
    .hc-desktop-nav { display: flex !important; margin-left: auto; }
    .hc-loc { margin-left: 0; width: 190px; }
    .hc-search { width: auto; flex: 1 1 260px; max-width: 520px; }
  }
  @media (min-width: 1024px) {
    .hc-head { flex-wrap: nowrap !important; }
    .hc-search { flex: 1 1 0; min-width: 0; }
  }
</style>
"""


def _location_text(value) -> str:
    return "All Pakistan" if value in (None, "", "All") else value


def render_header(
    on_home,
    on_bookings,
    on_profile,
    on_open_auth,
    on_logout,
    on_filter_change,
    unread_count_getter=None,
):
    state = app.storage.user
    state.setdefault("search", "")
    state.setdefault("category", "All")
    state.setdefault("location", "All")
    state.setdefault("sort", "default")
    state.setdefault("only_favs", False)

    ui.add_head_html(STYLES)

    # ---------- Location dialog ----------
    location_dialog = ui.dialog()

    def _set_location(value: str):
        with location_dialog:
            state["location"] = value
            location_dialog.close()
            if on_filter_change:
                on_filter_change()

    with location_dialog, ui.card().classes(
        "w-full max-w-md bg-[#0f172a] text-white border border-slate-800 p-5 gap-3 overflow-visible"
    ):
        with ui.row().classes("w-full items-center justify-between"):
            ui.label("Location select karein").classes("text-base font-bold text-white")
            ui.button(icon="close", on_click=location_dialog.close).props("flat round dense color=grey-4")

        area_input = render_location_autocomplete(
            label="Area ya city search karein",
            on_select=lambda loc: loc and _set_location(loc),
            width_class="w-full",
        )

        ui.label("Popular Locations").classes("text-[11px] font-bold uppercase tracking-wider text-sky-400")
        with ui.row().classes("w-full gap-2"):
            for place in LOCATIONS:
                ui.button(
                    _location_text(place),
                    on_click=lambda _, p=place: _set_location(p),
                ).props("outline dense rounded color=sky").classes("px-3")

    def _open_location():
        area_input.value = ""
        location_dialog.open()

    # ---------- Filter dialog ----------
    filter_drawer = ui.dialog()
    with filter_drawer, ui.card().classes(
        "w-full max-w-md bg-[#0f172a] text-white border border-slate-800 p-5 gap-4"
    ):
        with ui.row().classes("w-full items-center justify-between"):
            ui.label("Filter & Sort").classes("text-base font-bold text-white")
            ui.button(icon="close", on_click=filter_drawer.close).props("flat round dense color=grey-4")

        cat_select = ui.select(
            CATEGORIES,
            label="Service Category",
            value=state.get("category") or "All",
        ).props("dark outlined dense").classes("w-full")

        sort_select = ui.select(
            SORT_OPTIONS,
            label="Sort By",
            value=state.get("sort") or "default",
        ).props("dark outlined dense").classes("w-full")

        fav_switch = ui.switch(
            "Show Favourites Only",
            value=bool(state.get("only_favs")),
        ).props("color=amber")

        def _apply_filters():
            state["category"] = cat_select.value or "All"
            state["sort"] = sort_select.value or "default"
            state["only_favs"] = bool(fav_switch.value)
            filter_drawer.close()
            if on_filter_change:
                on_filter_change()

        def _reset_filters():
            state.update(
                {"search": "", "category": "All", "location": "All", "sort": "default", "only_favs": False}
            )
            cat_select.value = "All"
            sort_select.value = "default"
            fav_switch.value = False
            search_input.value = ""
            filter_drawer.close()
            if on_filter_change:
                on_filter_change()

        with ui.row().classes("w-full justify-end gap-2 pt-2"):
            ui.button("Reset", on_click=_reset_filters).props("flat color=grey-4")
            ui.button("Apply", on_click=_apply_filters).props("unelevated color=primary")

    def _open_filters():
        cat_select.value = state.get("category") or "All"
        sort_select.value = state.get("sort") or "default"
        fav_switch.value = bool(state.get("only_favs"))
        filter_drawer.open()

    def _toggle_favourites():
        if not state.get("uid"):
            ui.notify("Favourites dekhne ke liye pehle Login karein.", type="warning")
            if on_open_auth:
                on_open_auth()
            return

        state["only_favs"] = not bool(state.get("only_favs"))
        fav_switch.value = state["only_favs"]
        ui.notify(
            "Showing Favourites only" if state["only_favs"] else "Showing all providers",
            type="positive" if state["only_favs"] else "info",
        )
        if on_filter_change:
            on_filter_change()

    def _go_home():
        state["only_favs"] = False
        if on_home:
            on_home()

    # ---------- Top Header ----------
    with ui.header().classes(
        "w-full border-b border-slate-800/80 px-3 sm:px-6 py-2.5 text-white z-30"
    ):
        with ui.row().classes("hc-head w-full max-w-7xl mx-auto items-center gap-2 sm:gap-3"):
            # 1. Logo
            with ui.row().classes("items-center gap-2 cursor-pointer shrink-0 no-wrap").on("click", _go_home):
                with ui.element("div").classes(
                    "w-9 h-9 rounded-xl bg-gradient-to-br from-sky-500 to-indigo-600 "
                    "flex items-center justify-center shadow-md"
                ):
                    ui.icon("home_repair_service", size="20px").classes("text-white")
                ui.label("HomeCare").classes("text-base sm:text-lg font-extrabold tracking-tight text-white")

            # 2. Location
            ui.button(icon="location_on", on_click=_open_location).props(
                "outline color=sky"
            ).classes("hc-loc rounded-xl min-h-[40px]").bind_text_from(
                state, "location", backward=_location_text
            )

            # 3. Search + Filter
            def _on_search_change(e):
                state["search"] = e.value or ""
                if on_filter_change:
                    on_filter_change()

            with ui.row().classes("hc-search items-center gap-2 no-wrap"):
                search_input = (
                    ui.input(
                        placeholder="Search service, worker...",
                        value=state.get("search") or "",
                        on_change=_on_search_change,
                    )
                    .props("dark outlined dense debounce=250")
                    .classes("flex-1 min-w-0")
                )
                with search_input.add_slot("prepend"):
                    ui.icon("search", size="18px").classes("text-slate-400")

                ui.button(icon="tune", on_click=_open_filters).props(
                    "unelevated color=primary"
                ).classes("rounded-xl min-w-[40px] min-h-[40px] shrink-0").tooltip("Filters & Sort")

            # 4. Desktop navigation (right side)
            with ui.row().classes("hc-desktop-nav items-center gap-1 no-wrap"):
                unread = unread_count_getter() if callable(unread_count_getter) else 0
                bookings_btn = ui.button(
                    "Bookings", icon="event_note", on_click=on_bookings
                ).props("flat rounded color=grey-2")
                if unread:
                    bookings_btn.tooltip(f"{unread} booking updates")

                ui.button(
                    "Favourites",
                    icon="favorite" if state.get("only_favs") else "favorite_border",
                    on_click=_toggle_favourites,
                ).props("flat rounded color=amber")

                if state.get("uid"):
                    ui.button(
                        state.get("name") or "Profile", icon="person", on_click=on_profile
                    ).props("outline rounded color=sky")
                    ui.button(icon="logout", on_click=on_logout).props(
                        "flat round color=grey-4"
                    ).tooltip("Logout")
                else:
                    ui.button("Profile", icon="person", on_click=on_open_auth).props(
                        "outline rounded color=sky"
                    )

    # ---------- Mobile Bottom Navigation ----------
    only_favs_active = bool(state.get("only_favs"))
    with ui.footer().classes("md:hidden w-full border-t border-slate-800/80 px-2 py-1.5 z-30"):
        with ui.row().classes("w-full items-center justify-around"):
            with ui.column().classes("items-center gap-0 cursor-pointer py-1 px-2").on("click", _go_home):
                ui.icon("home", size="22px").classes("text-sky-400")
                ui.label("Home").classes("text-[11px] font-semibold text-slate-200")

            with ui.column().classes("items-center gap-0 cursor-pointer py-1 px-2").on("click", _toggle_favourites):
                ui.icon(
                    "favorite" if only_favs_active else "favorite_border", size="22px"
                ).classes("text-amber-400" if only_favs_active else "text-slate-300")
                ui.label("Favourites").classes("text-[11px] font-semibold text-slate-200")

            with ui.column().classes("items-center gap-0 cursor-pointer py-1 px-2").on("click", on_bookings):
                ui.icon("event_note", size="22px").classes("text-slate-300")
                ui.label("Bookings").classes("text-[11px] font-semibold text-slate-200")

            with ui.column().classes("items-center gap-0 cursor-pointer py-1 px-2").on(
                "click", on_profile if state.get("uid") else on_open_auth
            ):
                ui.icon("person", size="22px").classes("text-slate-300")
                ui.label("Profile").classes("text-[11px] font-semibold text-slate-200")