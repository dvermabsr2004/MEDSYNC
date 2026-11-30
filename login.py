"""
login.py
--------
Login screen. Validates credentials against the `users` table.

On success it calls `on_success(user_dict)` and stops its own event loop;
main.py then destroys this window and opens the dashboard.
"""

import customtkinter as ctk

import database as db
from utils import APP_NAME, APP_TAGLINE, load_logo, set_window_icon


class LoginWindow(ctk.CTk):
    def __init__(self, on_success):
        super().__init__()
        self.on_success = on_success

        self.title(f"{APP_NAME} - Login")
        self.resizable(False, False)
        self._center(440, 660)
        set_window_icon(self)

        # ---- Card ---------------------------------------------------------
        card = ctk.CTkFrame(self, corner_radius=16)
        card.pack(fill="both", expand=True, padx=30, pady=30)

        # Logo (falls back to a text title if the image can't be loaded)
        self.logo_image = load_logo("full", width=290)   # keep a reference so it isn't garbage-collected
        if self.logo_image:
            ctk.CTkLabel(card, text="", image=self.logo_image).pack(pady=(18, 10))
        else:
            ctk.CTkLabel(card, text=APP_NAME,
                         font=ctk.CTkFont(size=30, weight="bold")).pack(pady=(30, 0))
            ctk.CTkLabel(card, text=APP_TAGLINE, text_color="gray60").pack(pady=(0, 20))

        self.username_entry = ctk.CTkEntry(card, placeholder_text="Username",
                                           width=260, height=38)
        self.username_entry.pack(pady=6)

        self.password_entry = ctk.CTkEntry(card, placeholder_text="Password",
                                           show="•", width=260, height=38)
        self.password_entry.pack(pady=6)

        self.show_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(card, text="Show password", variable=self.show_var,
                        command=self._toggle_password).pack(pady=6)

        self.error_label = ctk.CTkLabel(card, text="", text_color="#e74c3c")
        self.error_label.pack(pady=(4, 0))

        ctk.CTkButton(card, text="Login", width=260, height=40,
                      command=self.attempt_login).pack(pady=(8, 10))

        ctk.CTkLabel(card, text="Default login: admin / admin123",
                     text_color="gray55", font=ctk.CTkFont(size=11)).pack()

        # Press Enter to log in
        self.bind("<Return>", lambda event: self.attempt_login())
        self.username_entry.focus()

    # ------------------------------------------------------------------
    def _center(self, width, height):
        """Place the window in the middle of the screen."""
        x = (self.winfo_screenwidth() - width) // 2
        y = (self.winfo_screenheight() - height) // 2
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _toggle_password(self):
        self.password_entry.configure(show="" if self.show_var.get() else "•")

    def attempt_login(self):
        username = self.username_entry.get().strip()
        password = self.password_entry.get()

        if not username or not password:
            self.error_label.configure(text="Please enter username and password.")
            return

        user = db.authenticate(username, password)
        if user is None:
            self.error_label.configure(text="Invalid username or password.")
            self.password_entry.delete(0, "end")
            return

        self.on_success(user)   # hand the user over to main.py
        self.quit()             # stop this window's loop (main.py destroys it)
