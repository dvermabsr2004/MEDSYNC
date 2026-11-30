"""
sales.py
--------
Sales History screen: browse past bills, filter by customer name / phone /
bill number and by date range, and re-open the saved PDF invoice.
"""

import os
from tkinter import messagebox

import customtkinter as ctk

import database as db
from utils import (clear_table, create_table, invoice_path, money, open_file,
                   parse_date)


class SalesView(ctk.CTkFrame):
    def __init__(self, parent, user):
        super().__init__(parent, fg_color="transparent")
        self.user = user

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(self, text="Sales History",
                     font=ctk.CTkFont(size=26, weight="bold")
                     ).grid(row=0, column=0, sticky="w", pady=(0, 10))

        self._build_filter_bar()
        self._build_table()
        self._build_footer()
        self.load_table()

    # ------------------------------------------------------------------
    def _build_filter_bar(self):
        bar = ctk.CTkFrame(self, corner_radius=12)
        bar.grid(row=1, column=0, sticky="ew", pady=(0, 10))

        self.keyword_entry = ctk.CTkEntry(bar, width=260,
                                          placeholder_text="Customer name / phone / bill no.")
        self.keyword_entry.pack(side="left", padx=(12, 6), pady=12)

        self.from_entry = ctk.CTkEntry(bar, width=130, placeholder_text="From YYYY-MM-DD")
        self.from_entry.pack(side="left", padx=6)
        self.to_entry = ctk.CTkEntry(bar, width=130, placeholder_text="To YYYY-MM-DD")
        self.to_entry.pack(side="left", padx=6)

        ctk.CTkButton(bar, text="Filter", width=80, command=self.load_table
                      ).pack(side="left", padx=6)
        ctk.CTkButton(bar, text="Reset", width=80, fg_color="gray40", hover_color="gray30",
                      command=self.reset_filters).pack(side="left", padx=6)

        self.keyword_entry.bind("<Return>", lambda e: self.load_table())
        self.from_entry.bind("<Return>", lambda e: self.load_table())
        self.to_entry.bind("<Return>", lambda e: self.load_table())

    def _build_table(self):
        columns = [
            ("bill", "Bill No.", 70, "center"),
            ("date", "Date & Time", 150, "center"),
            ("customer", "Customer", 150, "w"),
            ("phone", "Phone", 110, "center"),
            ("items", "Items", 330, "w"),
            ("total", "Total (incl. GST)", 120, "e"),
        ]
        container, self.tree = create_table(self, columns, height=14)
        container.grid(row=2, column=0, sticky="nsew")
        self.tree.bind("<Double-1>", lambda e: self.open_invoice())

    def _build_footer(self):
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.grid(row=3, column=0, sticky="ew", pady=(10, 0))

        ctk.CTkButton(footer, text="Open Invoice PDF", command=self.open_invoice
                      ).pack(side="left")
        ctk.CTkLabel(footer, text="(or double-click a row)", text_color="gray55"
                     ).pack(side="left", padx=8)

        self.summary_label = ctk.CTkLabel(footer, text="",
                                          font=ctk.CTkFont(size=14, weight="bold"))
        self.summary_label.pack(side="right")

    # ------------------------------------------------------------------
    def load_table(self):
        """Apply the filters and refresh the table."""
        date_from = self.from_entry.get().strip()
        date_to = self.to_entry.get().strip()

        for value, label in ((date_from, "From"), (date_to, "To")):
            if value and parse_date(value) is None:
                messagebox.showerror("Invalid date",
                                     f"'{label}' date must be in YYYY-MM-DD format.")
                return

        rows = db.get_sales(self.keyword_entry.get(), date_from, date_to)
        clear_table(self.tree)
        revenue = 0.0
        for r in rows:
            revenue += r["total_amount"]
            self.tree.insert(
                "", "end", iid=str(r["bill_id"]),
                values=(r["bill_id"], r["date"], r["customer_name"],
                        r["customer_phone"], r["items_summary"], money(r["total_amount"])))

        self.summary_label.configure(
            text=f"Bills: {len(rows)}    |    Revenue: {money(revenue)}")

    def reset_filters(self):
        for entry in (self.keyword_entry, self.from_entry, self.to_entry):
            entry.delete(0, "end")
        self.load_table()

    def open_invoice(self):
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning("No selection", "Select a bill from the table first.")
            return
        path = invoice_path(int(selection[0]))
        if not os.path.exists(path):
            messagebox.showinfo("Not found", f"No invoice PDF found at:\n{path}")
            return
        open_file(path)
