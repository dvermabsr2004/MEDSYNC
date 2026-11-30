"""
utils.py
--------
Small helpers shared by every screen:
  * input validators (date / price / integer)
  * a themed Treeview (table) factory that follows dark / light mode
  * money formatting and "open a file" helper
"""

import math
import os
import re
import subprocess
import sys
from datetime import datetime
from tkinter import messagebox, ttk

import customtkinter as ctk

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INVOICE_DIR = os.path.join(BASE_DIR, "invoices")
ASSETS_DIR = os.path.join(BASE_DIR, "assets")

# ---- Project branding -------------------------------------------------------
APP_NAME = "MedSync"
APP_TAGLINE = "Pharmacy Management & Billing System"
APP_WINDOW_TITLE = f"{APP_NAME} - {APP_TAGLINE}"


# --------------------------------------------------------------------------
# Branding helpers (logo + window icon)
# --------------------------------------------------------------------------
def load_logo(kind="full", width=280):
    """
    Return a CTkImage of the MedSync logo scaled to `width` px (aspect ratio kept),
    or None if the image file / Pillow is missing, so the app still runs without it.

    kind = "full" -> logo with the name and tagline
    kind = "icon" -> only the round symbol
    The dark-mode variant keeps the original light background so the dark
    "Sync" lettering stays readable on a dark theme.
    """
    try:
        from PIL import Image
    except ImportError:
        return None

    files = {
        "full": ("logo_full_transparent.png", "logo_full.png"),
        "icon": ("logo_icon.png", "logo_icon.png"),
    }
    light_name, dark_name = files[kind]
    try:
        light = Image.open(os.path.join(ASSETS_DIR, light_name))
        dark = Image.open(os.path.join(ASSETS_DIR, dark_name))
    except OSError:
        return None

    height = round(width * light.height / light.width)
    return ctk.CTkImage(light_image=light, dark_image=dark, size=(width, height))


def set_window_icon(window):
    """Use assets/app_icon.ico as the window/taskbar icon (Windows only)."""
    icon_path = os.path.join(ASSETS_DIR, "app_icon.ico")
    if not (sys.platform.startswith("win") and os.path.exists(icon_path)):
        return
    try:
        # CustomTkinter sets its own icon shortly after start-up, so apply ours after that
        window.after(250, lambda: window.iconbitmap(icon_path))
    except Exception:
        pass


# --------------------------------------------------------------------------
# Formatting / files
# --------------------------------------------------------------------------
def money(value):
    """Format a number as Indian rupees, e.g. 1234.5 -> '₹1,234.50'."""
    return f"₹{value:,.2f}"


def invoice_path(bill_id):
    """Where the PDF for a given bill is stored."""
    return os.path.join(INVOICE_DIR, f"Invoice_{bill_id}.pdf")


def open_file(path):
    """Open a file with the operating system's default application."""
    try:
        if sys.platform.startswith("win"):
            os.startfile(path)  # noqa: S606 (Windows only)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
    except Exception as exc:  # pragma: no cover
        messagebox.showerror("Cannot open file", str(exc))


# --------------------------------------------------------------------------
# Validators (return None when the input is invalid)
# --------------------------------------------------------------------------
def parse_date(text):
    """Strict YYYY-MM-DD -> datetime.date, or None."""
    text = text.strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return None
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        return None


def parse_price(text):
    """Positive finite number -> float (2 dp), or None."""
    try:
        value = float(text.strip())
    except ValueError:
        return None
    if not math.isfinite(value) or value <= 0:
        return None
    return round(value, 2)


def parse_int(text, minimum=0):
    """Whole number >= minimum -> int, or None."""
    text = text.strip()
    if not re.fullmatch(r"\d+", text):
        return None
    value = int(text)
    return value if value >= minimum else None


# --------------------------------------------------------------------------
# Themed table (ttk.Treeview) factory
# --------------------------------------------------------------------------
# (background, foreground) for coloured rows, per appearance mode
TAG_COLORS = {
    "Dark": {
        "expired": ("#7f1d1d", "#ffffff"),    # red
        "expiring": ("#b45309", "#ffffff"),   # orange
        "low": ("#8a6d0b", "#ffffff"),        # amber
    },
    "Light": {
        "expired": ("#fecaca", "#7f1d1d"),
        "expiring": ("#fed7aa", "#7c2d12"),
        "low": ("#fef08a", "#713f12"),
    },
}

# Solid colours for legend text / dashboard cards
ACCENT = {"blue": "#1f6aa5", "orange": "#e67e22", "red": "#c0392b", "green": "#27ae60"}


def apply_treeview_style():
    """Style ttk.Treeview to match the current CustomTkinter appearance mode."""
    dark = ctk.get_appearance_mode() == "Dark"
    bg = "#2b2b2b" if dark else "#ffffff"
    fg = "#ffffff" if dark else "#1a1a1a"
    head_bg = "#1f538d"
    selected = "#1f6aa5"

    style = ttk.Style()
    style.theme_use("clam")
    style.configure(
        "Custom.Treeview",
        background=bg, fieldbackground=bg, foreground=fg,
        rowheight=28, borderwidth=0, font=("Segoe UI", 10),
    )
    style.map(
        "Custom.Treeview",
        background=[("selected", selected)],
        foreground=[("selected", "#ffffff")],
    )
    style.configure(
        "Custom.Treeview.Heading",
        background=head_bg, foreground="#ffffff",
        relief="flat", font=("Segoe UI", 10, "bold"),
    )
    style.map("Custom.Treeview.Heading", background=[("active", "#2a6fb8")])


def create_table(parent, columns, height=10):
    """
    Build a Treeview with a vertical scrollbar.

    columns : list of (column_id, heading_text, width_px, anchor)
    Returns (container_frame, treeview). The caller places the container with
    pack()/grid() and uses the treeview to insert rows.
    """
    apply_treeview_style()
    container = ctk.CTkFrame(parent, fg_color="transparent")

    tree = ttk.Treeview(
        container,
        columns=[c[0] for c in columns],
        show="headings",
        style="Custom.Treeview",
        height=height,
        selectmode="browse",
    )
    for col_id, heading, width, anchor in columns:
        tree.heading(col_id, text=heading)
        tree.column(col_id, width=width, minwidth=40, anchor=anchor)

    scrollbar = ttk.Scrollbar(container, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scrollbar.set)
    tree.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    # Row colours for alerts
    mode = ctk.get_appearance_mode()
    for tag, (bg, fg) in TAG_COLORS[mode].items():
        tree.tag_configure(tag, background=bg, foreground=fg)

    return container, tree


def clear_table(tree):
    """Remove every row from a Treeview."""
    tree.delete(*tree.get_children())
