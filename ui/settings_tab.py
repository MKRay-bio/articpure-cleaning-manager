# ui/settings_tab.py
import tkinter as tk
from tkinter import ttk, messagebox

from data.database import get_company_settings, set_setting
from utils.db_backup import create_db_backup, list_backups, restore_db_backup

class SettingsTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.vars = {}
        self._build_scrollable_layout()
        self.create_widgets()
        self.load_settings()
        self.load_backups()

    # ---------------- Scrollable container ----------------
    def _build_scrollable_layout(self):
        # Canvas + scrollbar
        self.canvas = tk.Canvas(self, highlightthickness=0)
        self.v_scroll = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.v_scroll.set)

        self.v_scroll.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

        # Frame inside canvas
        self.inner = ttk.Frame(self.canvas)
        self.inner_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")

        # Resize handling
        self.inner.bind("<Configure>", self._on_frame_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)

        # Mouse wheel scroll (Windows)
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

    def _on_frame_configure(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, event):
        # Make inner frame match the canvas width
        self.canvas.itemconfig(self.inner_id, width=event.width)

    def _on_mousewheel(self, event):
        # Windows: event.delta is multiples of 120
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def create_backup_now(self):
        try:
            path = create_db_backup()
            messagebox.showinfo("Backup Created", f"Database backup created successfully:\n\n{path}")
        except Exception as e:
            messagebox.showerror("Backup Error", str(e))

    def load_backups(self):
        for item in self.backup_tree.get_children():
            self.backup_tree.delete(item)

        try:
            backups = list_backups()
        except Exception as e:
            messagebox.showerror("Backup Error", str(e))
            return

        for p in backups:
            try:
                stat = p.stat()
                modified = stat.st_mtime
                size_kb = stat.st_size / 1024.0
                import datetime
                modified_txt = datetime.datetime.fromtimestamp(modified).strftime("%Y-%m-%d %H:%M:%S")
                self.backup_tree.insert(
                    "",
                    "end",
                    iid=str(p),
                    values=(p.name, modified_txt, f"{size_kb:.1f}")
                )
            except Exception:
                continue

    def restore_selected_backup(self):
        sel = self.backup_tree.selection()
        if not sel:
            messagebox.showerror("Error", "Select a backup first.")
            return

        backup_path = sel[0]

        msg = (
            "Restore the selected backup?\n\n"
            "Important:\n"
            "• Current database will be replaced\n"
            "• A safety backup of the current database will be created first\n"
            "• The app will close after restore\n\n"
            "Continue?"
        )
        if not messagebox.askyesno("Confirm Restore", msg):
            return

        try:
            safety_backup = restore_db_backup(backup_path)
        except Exception as e:
            messagebox.showerror("Restore Error", str(e))
            return

        messagebox.showinfo(
            "Restore Complete",
            "Backup restored successfully.\n\n"
            f"Safety backup created:\n{safety_backup or '(not needed)'}\n\n"
            "The app will now close.\n"
            "Please reopen it."
        )

        root = self.winfo_toplevel()
        root.destroy()

    # ---------------- UI ----------------
    def create_widgets(self):
        wrap = ttk.Frame(self.inner)
        wrap.pack(fill="both", expand=True, padx=12, pady=12)

        title = ttk.Label(wrap, text="Company Settings", font=("Segoe UI", 14, "bold"))
        title.pack(anchor="w", pady=(0, 10))

        form = ttk.LabelFrame(wrap, text="Invoice / Contact details")
        form.pack(fill="x", padx=2, pady=8)

        def add_row(label, key, is_multiline=False):
            ttk.Label(form, text=label).pack(anchor="w", padx=10, pady=(8, 2))

            if is_multiline:
                txt = tk.Text(form, height=4, wrap="word")
                txt.pack(fill="x", padx=10)
                self.vars[key] = txt
            else:
                var = tk.StringVar()
                ent = ttk.Entry(form, textvariable=var)
                ent.pack(fill="x", padx=10)
                self.vars[key] = var

        add_row("Company Name", "company_name")
        add_row("Tagline", "company_tagline")
        add_row("Company Address (multiple lines)", "company_address", is_multiline=True)
        add_row("Phone", "company_phone")
        add_row("Email", "company_email")
        add_row("Org No (optional)", "org_no")
        add_row("Bank Account (optional)", "bank_account")
        add_row("Default VAT %", "default_vat_percent")
        add_row("Payment Terms Days (e.g. 14)", "payment_terms_days")

        # Buttons (always visible now because tab scrolls)
        btns = ttk.Frame(wrap)
        btns.pack(fill="x", pady=10)

        ttk.Button(btns, text="💾 Save Settings", command=self.save_settings).pack(side="left")
        ttk.Button(btns, text="🔄 Reload", command=self.load_settings).pack(side="left", padx=6)
        ttk.Button(btns, text="🗂 Create Backup Now", command=self.create_backup_now).pack(side="left", padx=6)
        self.status = ttk.Label(btns, text="", font=("Segoe UI", 10, "bold"))
        self.status.pack(side="right")

        # Small hint
        ttk.Label(wrap, text="Tip: Use mouse wheel to scroll.", font=("Segoe UI", 9)).pack(anchor="w", pady=(8, 0))

                # ---------- Backup manager ----------
        backup_box = ttk.LabelFrame(wrap, text="Database Backups")
        backup_box.pack(fill="both", expand=True, padx=2, pady=10)

        backup_btns = ttk.Frame(backup_box)
        backup_btns.pack(fill="x", padx=10, pady=(10, 6))

        ttk.Button(backup_btns, text="🔄 Refresh Backups", command=self.load_backups).pack(side="left")
        ttk.Button(backup_btns, text="♻ Restore Selected Backup", command=self.restore_selected_backup).pack(side="left", padx=6)

        self.backup_tree = ttk.Treeview(
            backup_box,
            columns=("filename", "modified", "size_kb"),
            show="headings",
            height=8
        )
        self.backup_tree.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.backup_tree.heading("filename", text="Backup File")
        self.backup_tree.heading("modified", text="Modified")
        self.backup_tree.heading("size_kb", text="Size (KB)")

        self.backup_tree.column("filename", width=360, anchor="w")
        self.backup_tree.column("modified", width=170, anchor="center")
        self.backup_tree.column("size_kb", width=100, anchor="e")

    # ---------------- Data ----------------
    def load_settings(self):
        s = get_company_settings()

        for key, widget in self.vars.items():
            if isinstance(widget, tk.Text):
                widget.delete("1.0", tk.END)
                widget.insert("1.0", s.get(key, ""))
            else:
                widget.set(s.get(key, ""))

        self.status.config(text="Loaded ✅")

    def save_settings(self):
        vat = self._get_value("default_vat_percent").strip()
        terms = self._get_value("payment_terms_days").strip()

        # Validate numeric fields lightly
        try:
            float(vat or "0")
        except ValueError:
            messagebox.showerror("Error", "Default VAT % must be a number.")
            return

        try:
            int(float(terms or "0"))
        except ValueError:
            messagebox.showerror("Error", "Payment Terms Days must be a number (e.g. 14).")
            return

        for key in self.vars.keys():
            val = self._get_value(key)
            set_setting(key, val)

        self.status.config(text="Saved ✅")
        messagebox.showinfo("Saved", "Company settings saved successfully.")

    def _get_value(self, key: str) -> str:
        widget = self.vars[key]
        if isinstance(widget, tk.Text):
            return widget.get("1.0", tk.END).strip()
        return widget.get().strip()
