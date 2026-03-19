# ui/apartments_tab.py
import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3

from data.database import DB_PATH


class ApartmentsTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.create_widgets()
        self.load_apartments()

    def create_widgets(self):
        # Top buttons
        btn_frame = ttk.Frame(self)
        btn_frame.pack(fill="x", pady=5, padx=5)

        ttk.Button(btn_frame, text="➕ Add Apartment", command=self.add_apartment).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="✏️ Edit Apartment", command=self.edit_apartment).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="🗑️ Delete Apartment", command=self.delete_apartment).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Refresh", command=self.load_apartments).pack(side="right", padx=5)

        # Table
        columns = (
            "id", "name", "address", "email", "frequency",
            "area_m2", "bedrooms", "bathrooms",
            "price_regular", "price_full", "price_deep", "price_maintenance"
        )

        self.tree = ttk.Treeview(self, columns=columns, show="headings")
        self.tree.pack(expand=True, fill="both", padx=5, pady=5)

        for col in columns:
            if col == "area_m2":
                title = "Area (m²)"
            elif col == "price_regular":
                title = "Price Regular"
            elif col == "price_full":
                title = "Price Full"
            elif col == "price_deep":
                title = "Price Deep"
            elif col == "price_maintenance":
                title = "Price Maintenance"
            else:
                title = col.replace("_", " ").title()

            self.tree.heading(col, text=title)

            # widths
            if col == "id":
                self.tree.column(col, width=60, anchor="center")
            elif col in ("bedrooms", "bathrooms"):
                self.tree.column(col, width=80, anchor="center")
            elif col == "area_m2":
                self.tree.column(col, width=90, anchor="center")
            elif col.startswith("price_"):
                self.tree.column(col, width=110, anchor="center")
            elif col == "frequency":
                self.tree.column(col, width=110, anchor="center")
            else:
                self.tree.column(col, width=180, anchor="w")

        # Double-click to edit
        self.tree.bind("<Double-1>", lambda e: self.edit_apartment())

    def load_apartments(self):
        for row in self.tree.get_children():
            self.tree.delete(row)

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()

        cur.execute("""
            SELECT id, name, address, email, frequency,
                   area_m2, bedrooms, bathrooms,
                   price_regular, price_full, price_deep, price_maintenance
            FROM apartments
            ORDER BY name
        """)

        for r in cur.fetchall():
            # Replace None with "" for display
            r = tuple("" if v is None else v for v in r)
            self.tree.insert("", "end", values=r)

        conn.close()

    def add_apartment(self):
        self.open_apartment_form()

    def edit_apartment(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showerror("Error", "Select an apartment first")
            return
        item = self.tree.item(selected[0])
        self.open_apartment_form(item["values"])

    def delete_apartment(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showerror("Error", "Select an apartment first")
            return
        item = self.tree.item(selected[0])
        apt_id = item["values"][0]

        if messagebox.askyesno("Confirm Delete", "Are you sure you want to delete this apartment?"):
            conn = sqlite3.connect(DB_PATH)
            cur = conn.cursor()
            cur.execute("DELETE FROM apartments WHERE id=?", (apt_id,))
            conn.commit()
            conn.close()
            self.load_apartments()

    def open_apartment_form(self, data=None):
        """
        data order from tree:
        (id, name, address, email, frequency, area_m2, bedrooms, bathrooms,
         price_regular, price_full, price_deep, price_maintenance)
        """
        win = tk.Toplevel(self)
        win.title("Apartment")
        win.geometry("420x620")
        win.resizable(False, False)

        form = ttk.Frame(win)
        form.pack(fill="both", expand=True, padx=12, pady=12)

        def add_field(label, default=""):
            ttk.Label(form, text=label).pack(anchor="w", pady=(8, 2))
            ent = ttk.Entry(form)
            ent.pack(fill="x")
            ent.insert(0, default)
            return ent

        # Defaults for add mode
        defaults = {
            "Name": "",
            "Address": "",
            "Email": "",
            "Frequency": "",
            "Area (m²)": "",
            "Bedrooms": "",
            "Bathrooms": "",
            "Price Regular": "500",
            "Price Full": "800",
            "Price Deep": "1200",
            "Price Maintenance": "600",
        }

        # If editing, populate defaults from data
        if data:
            defaults["Name"] = data[1]
            defaults["Address"] = data[2]
            defaults["Email"] = data[3]
            defaults["Frequency"] = data[4]
            defaults["Area (m²)"] = data[5]
            defaults["Bedrooms"] = data[6]
            defaults["Bathrooms"] = data[7]
            defaults["Price Regular"] = data[8]
            defaults["Price Full"] = data[9]
            defaults["Price Deep"] = data[10]
            defaults["Price Maintenance"] = data[11]

        # Create fields
        name_e = add_field("Name", str(defaults["Name"]))
        address_e = add_field("Address", str(defaults["Address"]))
        email_e = add_field("Email", str(defaults["Email"]))
        freq_e = add_field("Frequency", str(defaults["Frequency"]))

        area_e = add_field("Area (m²)", str(defaults["Area (m²)"]))
        bed_e = add_field("Bedrooms", str(defaults["Bedrooms"]))
        bath_e = add_field("Bathrooms", str(defaults["Bathrooms"]))

        pr_e = add_field("Price Regular", str(defaults["Price Regular"]))
        pf_e = add_field("Price Full", str(defaults["Price Full"]))
        pd_e = add_field("Price Deep", str(defaults["Price Deep"]))
        pm_e = add_field("Price Maintenance", str(defaults["Price Maintenance"]))

        def save():
            # Basic validation
            name = name_e.get().strip()
            if not name:
                messagebox.showerror("Error", "Name is required")
                return

            # Parse numeric fields safely (allow empty -> None)
            def parse_float(x):
                x = x.strip()
                return None if x == "" else float(x)

            def parse_int(x):
                x = x.strip()
                return None if x == "" else int(float(x))

            try:
                area = parse_float(area_e.get())
                bedrooms = parse_int(bed_e.get())
                bathrooms = parse_int(bath_e.get())

                price_regular = float(pr_e.get())
                price_full = float(pf_e.get())
                price_deep = float(pd_e.get())
                price_maintenance = float(pm_e.get())
            except ValueError:
                messagebox.showerror("Error", "Area/prices must be numbers. Bedrooms/bathrooms must be integers.")
                return

            values = (
                name,
                address_e.get().strip(),
                email_e.get().strip(),
                freq_e.get().strip(),
                area,
                bedrooms,
                bathrooms,
                price_regular,
                price_full,
                price_deep,
                price_maintenance,
            )

            conn = sqlite3.connect(DB_PATH)
            cur = conn.cursor()

            if data:  # update
                cur.execute("""
                    UPDATE apartments
                    SET name=?, address=?, email=?, frequency=?,
                        area_m2=?, bedrooms=?, bathrooms=?,
                        price_regular=?, price_full=?, price_deep=?, price_maintenance=?
                    WHERE id=?
                """, values + (data[0],))
            else:  # insert
                cur.execute("""
                    INSERT INTO apartments
                    (name, address, email, frequency,
                     area_m2, bedrooms, bathrooms,
                     price_regular, price_full, price_deep, price_maintenance)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?)
                """, values)

            conn.commit()
            conn.close()

            self.load_apartments()
            win.destroy()

        btns = ttk.Frame(form)
        btns.pack(fill="x", pady=15)

        ttk.Button(btns, text="Save", command=save).pack(side="left")
        ttk.Button(btns, text="Cancel", command=win.destroy).pack(side="right")
