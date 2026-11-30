"""
inventory.py
------------
Inventory Management screen: add, update, delete and search medicines.
Rows are colour-coded (red = expired, orange = expiring soon, amber = low stock).
"""

import sqlite3
from tkinter import messagebox

import customtkinter as ctk

import database as db
from utils import (clear_table, create_table, money, parse_date, parse_int,
                   parse_price)


class InventoryView(ctk.CTkFrame):
    def __init__(self, parent, user):
        super().__init__(parent, fg_color="transparent")
        self.user = user
        self.selected_id = None     # med_id of the row currently loaded in the form
        self.entries = {}           # field name -> CTkEntry

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(4, weight=1)

        self._build_header()
        self._build_form()
        self._build_buttons()
        self._build_search_bar()
        self._build_table()
        self.load_table()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------
    def _build_header(self):
        ctk.CTkLabel(self, text="Inventory Management",
                     font=ctk.CTkFont(size=26, weight="bold")
                     ).grid(row=0, column=0, sticky="w", pady=(0, 10))

    def _build_form(self):
        form = ctk.CTkFrame(self, corner_radius=12)
        form.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        for col in range(3):
            form.grid_columnconfigure(col, weight=1)

        fields = [
            ("name", "Medicine Name", "e.g. Paracetamol 500mg"),
            ("company", "Company", "e.g. Cipla"),
            ("batch_no", "Batch No.", "e.g. PCM2401"),
            ("expiry_date", "Expiry Date (YYYY-MM-DD)", "e.g. 2027-12-31"),
            ("price", "Price per unit (₹)", "e.g. 45.50"),
            ("quantity", "Quantity", "e.g. 100"),
        ]
        for index, (key, label, placeholder) in enumerate(fields):
            row, col = divmod(index, 3)
            cell = ctk.CTkFrame(form, fg_color="transparent")
            cell.grid(row=row, column=col, sticky="ew", padx=12, pady=8)
            ctk.CTkLabel(cell, text=label, anchor="w").pack(fill="x")
            entry = ctk.CTkEntry(cell, placeholder_text=placeholder)
            entry.pack(fill="x")
            self.entries[key] = entry

    def _build_buttons(self):
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=2, column=0, sticky="ew", pady=(0, 10))

        ctk.CTkButton(bar, text="Add", width=110, fg_color="#27ae60",
                      hover_color="#1e8449", command=self.add_medicine).pack(side="left", padx=(0, 8))
        ctk.CTkButton(bar, text="Update", width=110,
                      command=self.update_medicine).pack(side="left", padx=8)

        self.delete_btn = ctk.CTkButton(bar, text="Delete", width=110, fg_color="#c0392b",
                                        hover_color="#922b21", command=self.delete_medicine)
        self.delete_btn.pack(side="left", padx=8)
        if self.user["role"] != "Admin":
            self.delete_btn.configure(state="disabled")   # only Admin may delete

        ctk.CTkButton(bar, text="Clear Form", width=110, fg_color="gray40",
                      hover_color="gray30", command=self.clear_form).pack(side="left", padx=8)

        if self.user["role"] != "Admin":
            ctk.CTkLabel(bar, text="(Delete is restricted to Admin)",
                         text_color="gray55").pack(side="left", padx=8)

    def _build_search_bar(self):
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=3, column=0, sticky="ew", pady=(0, 8))

        self.search_entry = ctk.CTkEntry(bar, width=340,
                                         placeholder_text="Search by medicine name or batch no...")
        self.search_entry.pack(side="left")
        self.search_entry.bind("<KeyRelease>", lambda e: self.load_table())

        ctk.CTkButton(bar, text="Reset", width=80, fg_color="gray40", hover_color="gray30",
                      command=self.reset_search).pack(side="left", padx=8)

        self.count_label = ctk.CTkLabel(bar, text="", text_color="gray60")
        self.count_label.pack(side="right")

    def _build_table(self):
        columns = [
            ("id", "ID", 50, "center"),
            ("name", "Medicine", 200, "w"),
            ("company", "Company", 140, "w"),
            ("batch", "Batch No.", 100, "w"),
            ("expiry", "Expiry", 100, "center"),
            ("price", "Price", 90, "e"),
            ("qty", "Qty", 70, "center"),
            ("status", "Status", 200, "w"),
        ]
        container, self.tree = create_table(self, columns, height=10)
        container.grid(row=4, column=0, sticky="nsew")
        self.tree.bind("<<TreeviewSelect>>", self.on_row_select)

    # ------------------------------------------------------------------
    # Table / form helpers
    # ------------------------------------------------------------------
    def load_table(self):
        """Reload the table using the current search text."""
        clear_table(self.tree)
        rows = db.search_medicines(self.search_entry.get())
        for r in rows:
            tag, label = db.medicine_status(r["expiry_date"], r["quantity"])
            self.tree.insert(
                "", "end", iid=str(r["med_id"]),
                values=(r["med_id"], r["name"], r["company"], r["batch_no"],
                        r["expiry_date"], money(r["price"]), r["quantity"], label),
                tags=(tag,) if tag else (),
            )
        self.count_label.configure(text=f"Showing {len(rows)} medicine(s)")

    def reset_search(self):
        self.search_entry.delete(0, "end")
        self.load_table()

    def clear_form(self):
        for entry in self.entries.values():
            entry.delete(0, "end")
        self.selected_id = None
        if self.tree.selection():
            self.tree.selection_remove(self.tree.selection())

    def on_row_select(self, _event=None):
        """Copy the clicked row into the form so it can be edited."""
        selection = self.tree.selection()
        if not selection:
            return
        med = db.get_medicine(int(selection[0]))
        if med is None:
            return
        self.selected_id = med["med_id"]
        values = {
            "name": med["name"], "company": med["company"], "batch_no": med["batch_no"],
            "expiry_date": med["expiry_date"], "price": med["price"], "quantity": med["quantity"],
        }
        for key, entry in self.entries.items():
            entry.delete(0, "end")
            entry.insert(0, str(values[key]))

    def _validated_input(self):
        """Validate the form. Returns a tuple of clean values, or None after
        showing an error message."""
        name = self.entries["name"].get().strip()
        company = self.entries["company"].get().strip()
        batch_no = self.entries["batch_no"].get().strip()

        if not name or not company or not batch_no:
            messagebox.showerror("Missing data", "Name, Company and Batch No. are required.")
            return None

        expiry = parse_date(self.entries["expiry_date"].get())
        if expiry is None:
            messagebox.showerror("Invalid date",
                                 "Expiry date must be a real date in YYYY-MM-DD format.\n"
                                 "Example: 2027-12-31")
            return None

        price = parse_price(self.entries["price"].get())
        if price is None:
            messagebox.showerror("Invalid price", "Price must be a number greater than 0.")
            return None

        quantity = parse_int(self.entries["quantity"].get(), minimum=0)
        if quantity is None:
            messagebox.showerror("Invalid quantity",
                                 "Quantity must be a whole number (0 or more).")
            return None

        return name, company, batch_no, expiry.strftime("%Y-%m-%d"), price, quantity

    # ------------------------------------------------------------------
    # Button actions
    # ------------------------------------------------------------------
    def add_medicine(self):
        data = self._validated_input()
        if data is None:
            return
        try:
            db.add_medicine(*data)
        except sqlite3.IntegrityError:
            messagebox.showerror("Duplicate",
                                 "A medicine with the same name and batch number already exists.")
            return
        messagebox.showinfo("Success", f"'{data[0]}' added to inventory.")
        self.clear_form()
        self.load_table()

    def update_medicine(self):
        if self.selected_id is None:
            messagebox.showwarning("No selection", "Select a medicine from the table first.")
            return
        data = self._validated_input()
        if data is None:
            return
        try:
            db.update_medicine(self.selected_id, *data)
        except sqlite3.IntegrityError:
            messagebox.showerror("Duplicate",
                                 "Another medicine already uses this name and batch number.")
            return
        messagebox.showinfo("Success", "Medicine updated successfully.")
        self.clear_form()
        self.load_table()

    def delete_medicine(self):
        if self.user["role"] != "Admin":
            messagebox.showerror("Not allowed", "Only an Admin can delete medicines.")
            return
        if self.selected_id is None:
            messagebox.showwarning("No selection", "Select a medicine from the table first.")
            return
        name = self.entries["name"].get()
        if messagebox.askyesno("Confirm delete", f"Delete '{name}' permanently?"):
            db.delete_medicine(self.selected_id)
            self.clear_form()
            self.load_table()
