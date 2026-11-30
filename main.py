"""
main.py
-------
Application entry point.

Run with:   python main.py

Flow: init database -> Login window -> Main window (sidebar + content area).
Logging out returns to the login screen.

This file contains:
  * DashboardView  - "Dashboard & Store Health" (stat cards, urgent alerts,
                     recent sales, New Sale button)
  * SettingsView   - account info + Light/Dark appearance switch
  * MainApp        - window with the left sidebar navigation (MedSync logo + menu)
"""

import tkinter as tk
from datetime import date

import customtkinter as ctk

import database as db
from billing import BillingView
from inventory import InventoryView
from login import LoginWindow
from sales import SalesView
from utils import APP_NAME, APP_WINDOW_TITLE, load_logo, money, set_window_icon

# --------------------------------------------------------------------------
# Theme colours as (light, dark) pairs - CustomTkinter picks the right one
# --------------------------------------------------------------------------
PAGE_BG = ("#fafafa", "#1c1c1c")
SIDEBAR_BG = ("#f6f4ee", "#232323")
CARD_BG = ("#ffffff", "#2b2b2b")
CARD_BORDER = ("#d9d9d9", "#444444")
SEPARATOR = ("#dcdad4", "#3d3d3d")
TEXT = ("#111111", "#f0f0f0")
MUTED = ("#6b6b6b", "#a0a0a0")
NAV_ACTIVE_BG = ("#e9e7e1", "#3a3a3a")
NAV_HOVER_BG = ("#ebe9e3", "#333333")

# (background, text) pairs for the small coloured badges
BADGE_BLUE = ("#dbeafe", "#1e3a8a")
BADGE_AMBER = ("#fbbf24", "#1f2937")
BADGE_RED = ("#dc2626", "#ffffff")
BADGE_GREEN = ("#bbf7d0", "#14532d")

# Simple Unicode sidebar icons - change them here if you like
ICONS = {
    "dashboard": "▦",
    "inventory": "▣",
    "billing": "▤",
    "sales": "☰",
    "settings": "⚙",
    "logout": "➜",
}


def make_card(parent):
    """A white rounded card with a thin border (used all over the dashboard)."""
    return ctk.CTkFrame(parent, corner_radius=12, fg_color=CARD_BG,
                        border_width=1, border_color=CARD_BORDER)


def make_badge(parent, text, colors, size=14):
    """A small rounded coloured label, e.g. the red '4 Units' pill."""
    return ctk.CTkLabel(parent, text=f"  {text}  ", fg_color=colors[0],
                        text_color=colors[1], corner_radius=6, height=28,
                        font=ctk.CTkFont(size=size, weight="bold"))


# ==========================================================================
# Dashboard
# ==========================================================================
class DashboardView(ctk.CTkFrame):
    def __init__(self, parent, user, navigate=None):
        super().__init__(parent, fg_color="transparent")
        self.user = user
        self.navigate = navigate     # function(view_key) used by the New Sale button

        self.grid_columnconfigure((0, 1), weight=1, uniform="panel")
        self.grid_rowconfigure(2, weight=1)

        self._build_header()
        self._build_stat_cards()
        self._build_alerts_panel()
        self._build_recent_sales_panel()

    # ---- Header -----------------------------------------------------------
    def _build_header(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 20))

        ctk.CTkLabel(header, text="Dashboard & Store Health", text_color=TEXT,
                     font=ctk.CTkFont(size=30, weight="bold")).pack(side="left")

        ctk.CTkButton(header, text="+  New Sale", height=42, width=140,
                      fg_color="#2563eb", hover_color="#1d4ed8",
                      font=ctk.CTkFont(size=16),
                      command=self._new_sale).pack(side="right")
        ctk.CTkLabel(header, text=f"Date: {date.today().strftime('%d %b %Y')}",
                     text_color=MUTED, font=ctk.CTkFont(size=15)
                     ).pack(side="right", padx=18)

    def _new_sale(self):
        if self.navigate:
            self.navigate("billing")

    # ---- Four stat cards ----------------------------------------------------
    def _build_stat_cards(self):
        stats = db.get_dashboard_stats()
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 20))
        for col in range(4):
            row.grid_columnconfigure(col, weight=1, uniform="stat")

        cards = [
            ("Total Medicines", str(stats["total"]), BADGE_BLUE),
            ("Expiring Soon", str(stats["expiring"]), BADGE_AMBER),
            ("Low Stock", str(stats["low_stock"]), BADGE_RED),
            ("Today's Revenue", f"₹{stats['revenue']:,.0f}", BADGE_GREEN),
        ]
        for col, (title, value, colors) in enumerate(cards):
            card = make_card(row)
            card.grid(row=0, column=col, sticky="nsew", padx=6)

            top = ctk.CTkFrame(card, fg_color="transparent")
            top.pack(fill="x", padx=18, pady=(16, 0))
            ctk.CTkLabel(top, text=title, text_color=TEXT,
                         font=ctk.CTkFont(size=15)).pack(side="left")
            make_badge(top, value, colors, size=13).pack(side="right")

            ctk.CTkLabel(card, text=value, text_color=TEXT, anchor="w",
                         font=ctk.CTkFont(size=38, weight="bold")
                         ).pack(fill="x", padx=18, pady=(6, 16))

    # ---- Urgent alerts ------------------------------------------------------
    def _build_alerts_panel(self):
        card = make_card(self)
        card.grid(row=2, column=0, sticky="nsew", padx=(6, 8))

        ctk.CTkLabel(card, text="Urgent Alerts Table", text_color=TEXT, anchor="w",
                     font=ctk.CTkFont(size=22, weight="bold")
                     ).pack(fill="x", padx=20, pady=(18, 4))

        scroll = ctk.CTkScrollableFrame(card, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        groups = db.get_alert_groups()
        sections = [("Expired", "expired"), ("Expiring Soon", "expiring"),
                    ("Low Stock", "low")]
        has_alerts = False

        for title, key in sections:
            if not groups[key]:
                continue
            has_alerts = True
            ctk.CTkLabel(scroll, text=title, text_color=TEXT, anchor="w",
                         font=ctk.CTkFont(size=17, weight="bold")
                         ).pack(fill="x", padx=8, pady=(12, 6))
            for med, days in groups[key]:
                text, colors = self._badge_for(key, med, days)
                self._alert_row(scroll, med["name"], text, colors)

        if not has_alerts:
            ctk.CTkLabel(scroll, text="All clear. No expired, expiring or low-stock medicines.",
                         text_color=MUTED).pack(padx=8, pady=20)

    @staticmethod
    def _badge_for(key, med, days):
        """Return (badge_text, colours) for an alert row."""
        if key == "expired":
            return f"Expired {abs(days)}d ago", BADGE_RED
        if key == "expiring":
            text = "Expires today" if days == 0 else f"{days} day(s) left"
            return text, BADGE_RED if days <= 7 else BADGE_AMBER
        qty = med["quantity"]
        text = f"{qty} Unit" if qty == 1 else f"{qty} Units"
        return text, BADGE_RED if qty <= 5 else BADGE_AMBER

    @staticmethod
    def _alert_row(parent, name, badge_text, colors):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x")
        ctk.CTkFrame(row, height=1, fg_color=SEPARATOR).pack(fill="x", padx=8)
        inner = ctk.CTkFrame(row, fg_color="transparent")
        inner.pack(fill="x", padx=8, pady=10)
        ctk.CTkLabel(inner, text=f"{name} -", text_color=TEXT,
                     font=ctk.CTkFont(size=16)).pack(side="left")
        make_badge(inner, badge_text, colors).pack(side="left", padx=8)

    # ---- Recent sales -------------------------------------------------------
    def _build_recent_sales_panel(self):
        card = make_card(self)
        card.grid(row=2, column=1, sticky="new", padx=(8, 6))

        ctk.CTkLabel(card, text="Recent Sales Activity", text_color=TEXT, anchor="w",
                     font=ctk.CTkFont(size=22, weight="bold")
                     ).pack(fill="x", padx=20, pady=(18, 10))

        sales = db.get_recent_sales(5)
        if not sales:
            ctk.CTkLabel(card, text="No sales yet. Click 'New Sale' to create the first bill.",
                         text_color=MUTED).pack(padx=20, pady=(10, 24), anchor="w")
            return

        for sale in sales:
            ctk.CTkFrame(card, height=1, fg_color=SEPARATOR).pack(fill="x", padx=20)
            text = (f"Bill #{sale['bill_id']} - {sale['customer_name']} - "
                    f"{money(sale['total_amount'])} (Complete)")
            ctk.CTkLabel(card, text=text, text_color=TEXT, anchor="w",
                         font=ctk.CTkFont(size=16)
                         ).pack(fill="x", padx=28, pady=12)
        ctk.CTkFrame(card, height=8, fg_color="transparent").pack()


# ==========================================================================
# Settings
# ==========================================================================
class SettingsView(ctk.CTkFrame):
    def __init__(self, parent, user, on_theme_change=None):
        super().__init__(parent, fg_color="transparent")
        self.on_theme_change = on_theme_change

        ctk.CTkLabel(self, text="Settings", text_color=TEXT,
                     font=ctk.CTkFont(size=30, weight="bold")
                     ).pack(anchor="w", pady=(0, 20))

        # Account card
        account = make_card(self)
        account.pack(fill="x", pady=(0, 16))
        ctk.CTkLabel(account, text="Account", text_color=TEXT, anchor="w",
                     font=ctk.CTkFont(size=20, weight="bold")
                     ).pack(fill="x", padx=20, pady=(16, 6))
        ctk.CTkLabel(account, text=f"Username:  {user['username']}", text_color=TEXT,
                     anchor="w", font=ctk.CTkFont(size=15)).pack(fill="x", padx=20)
        ctk.CTkLabel(account, text=f"Role:  {user['role']}", text_color=TEXT,
                     anchor="w", font=ctk.CTkFont(size=15)
                     ).pack(fill="x", padx=20, pady=(2, 16))

        # Appearance card
        look = make_card(self)
        look.pack(fill="x")
        ctk.CTkLabel(look, text="Appearance", text_color=TEXT, anchor="w",
                     font=ctk.CTkFont(size=20, weight="bold")
                     ).pack(fill="x", padx=20, pady=(16, 8))
        self.theme_switch = ctk.CTkSegmentedButton(
            look, values=["Light", "Dark"], command=self._change_theme)
        self.theme_switch.set(ctk.get_appearance_mode())
        self.theme_switch.pack(anchor="w", padx=20, pady=(0, 18))

    def _change_theme(self, mode):
        if self.on_theme_change:
            self.on_theme_change(mode)


# ==========================================================================
# Main window with sidebar navigation
# ==========================================================================
class MainApp(ctk.CTk):
    NAV_ITEMS = [
        ("Dashboard", "dashboard"),
        ("Inventory", "inventory"),
        ("Billing/POS", "billing"),
        ("Sales History", "sales"),
        ("Settings", "settings"),
    ]
    VIEWS = {
        "dashboard": DashboardView,
        "inventory": InventoryView,
        "billing": BillingView,
        "sales": SalesView,
        "settings": SettingsView,
    }

    def __init__(self, user):
        super().__init__()
        self.user = user
        self.logout_requested = False
        self.current_view = None
        self.nav_buttons = {}

        self.title(APP_WINDOW_TITLE)
        set_window_icon(self)
        self.geometry("1320x780")
        self.minsize(1180, 700)
        self.configure(fg_color=PAGE_BG)

        self.grid_columnconfigure(2, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._build_sidebar()
        ctk.CTkFrame(self, width=1, corner_radius=0, fg_color=SEPARATOR
                     ).grid(row=0, column=1, sticky="ns")

        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.grid(row=0, column=2, sticky="nsew", padx=26, pady=26)

        self.show_view("dashboard")

    # ------------------------------------------------------------------
    def _build_sidebar(self):
        sidebar = ctk.CTkFrame(self, width=250, corner_radius=0, fg_color=SIDEBAR_BG)
        sidebar.grid(row=0, column=0, sticky="nsw")
        sidebar.grid_propagate(False)
        sidebar.grid_columnconfigure(0, weight=1)
        sidebar.grid_rowconfigure(len(self.NAV_ITEMS) + 2, weight=1)   # spacer

        # Brand block: logo symbol + app name
        brand = ctk.CTkFrame(sidebar, fg_color="transparent")
        brand.grid(row=0, column=0, padx=18, pady=(22, 6), sticky="w")
        self.brand_icon = load_logo("icon", width=40)   # keep a reference
        if self.brand_icon:
            ctk.CTkLabel(brand, text="", image=self.brand_icon).pack(side="left")
        ctk.CTkLabel(brand, text=APP_NAME, text_color=TEXT,
                     font=ctk.CTkFont(size=24, weight="bold")
                     ).pack(side="left", padx=(10 if self.brand_icon else 0, 0))

        for row, (text, key) in enumerate(self.NAV_ITEMS, start=1):
            btn = self._nav_button(sidebar, f"{ICONS[key]}   {text}",
                                   lambda k=key: self.show_view(k))
            btn.grid(row=row, column=0, padx=14, pady=(18 if row == 1 else 5, 5), sticky="ew")
            self.nav_buttons[key] = btn

        ctk.CTkFrame(sidebar, height=1, fg_color=SEPARATOR
                     ).grid(row=len(self.NAV_ITEMS) + 3, column=0, padx=14, pady=(0, 8), sticky="ew")
        self._nav_button(sidebar, f"{ICONS['logout']}   Logout", self.logout
                         ).grid(row=len(self.NAV_ITEMS) + 4, column=0, padx=14,
                                pady=(0, 18), sticky="ew")

    @staticmethod
    def _nav_button(parent, text, command):
        return ctk.CTkButton(parent, text=text, anchor="w", height=48, corner_radius=8,
                             fg_color="transparent", text_color=TEXT,
                             hover_color=NAV_HOVER_BG, font=ctk.CTkFont(size=16),
                             command=command)

    # ------------------------------------------------------------------
    def show_view(self, key):
        """Replace the content area with a fresh instance of the chosen screen
        (so every visit shows up-to-date data)."""
        for child in self.content.winfo_children():
            child.destroy()

        extra = {
            "dashboard": {"navigate": self.show_view},
            "settings": {"on_theme_change": self.change_theme},
        }.get(key, {})
        view = self.VIEWS[key](self.content, self.user, **extra)
        view.pack(fill="both", expand=True)
        self.current_view = key

        for name, btn in self.nav_buttons.items():
            btn.configure(fg_color=NAV_ACTIVE_BG if name == key else "transparent")

    def change_theme(self, mode):
        ctk.set_appearance_mode(mode)
        self.show_view(self.current_view)   # rebuild so table colours match the theme

    def logout(self):
        self.logout_requested = True
        self.quit()


# ==========================================================================
# Entry point
# ==========================================================================
def _safe_destroy(window):
    """Destroy a Tk window, ignoring the error if it is already gone."""
    try:
        window.destroy()
    except tk.TclError:
        pass


def main():
    db.init_db()
    ctk.set_appearance_mode("Light")       # "Light", "Dark" or "System"
    ctk.set_default_color_theme("blue")

    while True:
        # ---- Login ----------------------------------------------------
        session = {}
        login = LoginWindow(on_success=session.update)
        login.mainloop()
        _safe_destroy(login)
        if not session:                    # window closed without logging in
            break

        # ---- Main application ------------------------------------------
        app = MainApp(session)
        app.mainloop()
        _safe_destroy(app)
        if not app.logout_requested:       # window closed -> exit program
            break


if __name__ == "__main__":
    main()
