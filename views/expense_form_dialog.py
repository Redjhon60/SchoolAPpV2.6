"""
Expense Form Dialog  –  create / edit an expense definition.
Each expense generates 12 expense_months automatically on creation.
For Variable type the user sets per-month amounts in a grid.
"""
import customtkinter as ctk
from utils.theme import COLORS, font_title, font_subtitle, font_body, font_button
from models.expense import Expense, EXPENSE_MONTHS, FIXED_TYPES, VARIABLE_TYPES
from database.db_manager import DatabaseManager
from views.widgets import ToastNotification


class ExpenseFormDialog(ctk.CTkToplevel):

    def __init__(self, master, expense_id=None, on_save=None):
        super().__init__(master)
        self.expense_id = expense_id
        self.on_save    = on_save
        self.is_edit    = expense_id is not None
        self.db         = DatabaseManager()
        self._per_month_entries = {}   # month → CTkEntry (Variable type only)
        self.type_var = ctk.StringVar()

        self.title("Modifier dépense" if self.is_edit else "Nouvelle dépense")
        self.geometry("660x700")
        self.minsize(580, 580)
        self.grab_set(); self.transient(master)

        self._existing = Expense.get_by_id(expense_id) if self.is_edit else {}
        if self.is_edit:
            self._existing_months = Expense.get_months(expense_id)

        self._build_ui()
        self._center(master)

    def _center(self, m):
        self.update_idletasks()
        x = m.winfo_x() + m.winfo_width()//2  - self.winfo_width()//2
        y = m.winfo_y() + m.winfo_height()//2 - self.winfo_height()//2
        self.geometry(f"+{x}+{y}")

    def _card(self, p):
        return ctk.CTkFrame(p, fg_color=("white", COLORS["card_dark"]),
                             corner_radius=12, border_width=1,
                             border_color=("#E2E8F0", COLORS["border_dark"]))

    def _build_ui(self):
        hdr = ctk.CTkFrame(self, fg_color=COLORS["primary"], corner_radius=0, height=62)
        hdr.pack(fill="x")
        ctk.CTkLabel(hdr, text="✏️ Dépense" if self.is_edit else "➕ Nouvelle Dépense",
                      font=font_title(), text_color="white").pack(side="left", padx=18, pady=14)
        ctk.CTkButton(hdr, text="✕", width=36, height=36, corner_radius=8,
                       fg_color=COLORS["danger"], hover_color="#B91C1C",
                       text_color="white", command=self.destroy).pack(side="right", padx=12)

        scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=18, pady=10)
        scroll.grid_columnconfigure(0, weight=1)
        scroll.grid_columnconfigure(1, weight=1)

        e  = self._existing
        sy = self.db.get_setting("current_school_year", "2025/2026")

        # ── Expense Name ──────────────────────────────────────────────
        self.name_entry = self._field(scroll, "Nom de la dépense *", e.get("expense_name",""), 0, 0, 2)

        # ── Type ──────────────────────────────────────────────────────
        f_type = ctk.CTkFrame(scroll, fg_color="transparent")
        f_type.grid(row=1, column=0, sticky="ew", padx=6, pady=5)
        ctk.CTkLabel(f_type, text="Type *", font=font_body(), anchor="w").pack(anchor="w")
        all_types = ["Fixe"] + FIXED_TYPES + ["Variable"] + VARIABLE_TYPES
        self.type_menu = ctk.CTkOptionMenu(
            f_type, values=all_types, variable=self.type_var,
            fg_color=COLORS["primary"], button_color=COLORS["primary_hover"],
            command=self._on_type_change,
        )
        saved_type = e.get("expense_type", "Loyer")
        self.type_var.set(saved_type)
        self.type_menu.pack(fill="x", pady=(2,0))

        # ── School Year ───────────────────────────────────────────────
        f_yr = ctk.CTkFrame(scroll, fg_color="transparent")
        f_yr.grid(row=1, column=1, sticky="ew", padx=6, pady=5)
        ctk.CTkLabel(f_yr, text="Année scolaire *", font=font_body(), anchor="w").pack(anchor="w")
        years = [sy, self.db.get_setting("next_school_year", "2026/2027")]
        self.year_menu = ctk.CTkOptionMenu(
            f_yr, values=years, fg_color=COLORS["primary"],
            button_color=COLORS["primary_hover"],
        )
        self.year_menu.set(e.get("annee_scolaire", sy))
        self.year_menu.pack(fill="x", pady=(2,0))

        # ── Monthly Amount (Fixe) ─────────────────────────────────────
        self.amt_entry = self._field(
            scroll, "Montant mensuel (DH) *",
            str(e.get("monthly_amount","") or ""), 2, 0
        )

        # ── Notes ─────────────────────────────────────────────────────
        self.notes_entry = self._field(scroll, "Notes", e.get("notes",""), 2, 1)

        # ── Variable per-month amounts panel ──────────────────────────
        self.var_panel = self._card(scroll)
        self.var_panel.grid(row=3, column=0, columnspan=2, sticky="ew", padx=6, pady=10)
        ctk.CTkLabel(self.var_panel, text="📅 Montants par mois (Variable)",
                      font=font_subtitle()).pack(anchor="w", padx=14, pady=(10,4))
        self._var_grid = ctk.CTkFrame(self.var_panel, fg_color="transparent")
        self._var_grid.pack(fill="x", padx=14, pady=(0,12))
        self._build_var_grid()

        # ── Save ──────────────────────────────────────────────────────
        ctk.CTkButton(
            scroll, text="💾 Enregistrer", font=font_button(), height=44,
            fg_color=COLORS["success"], hover_color="#16A34A",
            command=self._save,
        ).grid(row=4, column=0, columnspan=2, sticky="ew", padx=6, pady=16)

        self._on_type_change(self.type_var.get())

    def _field(self, parent, label, value, row, col, span=1):
        f = ctk.CTkFrame(parent, fg_color="transparent")
        f.grid(row=row, column=col, columnspan=span, sticky="ew", padx=6, pady=5)
        ctk.CTkLabel(f, text=label, font=font_body(), anchor="w").pack(anchor="w")
        e = ctk.CTkEntry(f, font=font_body())
        e.insert(0, str(value) if value is not None else "")
        e.pack(fill="x", pady=(2,0))
        return e

    def _build_var_grid(self):
        for w in self._var_grid.winfo_children(): w.destroy()
        self._per_month_entries.clear()
        existing_months = getattr(self, "_existing_months", {})
        for i, month in enumerate(EXPENSE_MONTHS):
            r, col = divmod(i, 3)
            f = ctk.CTkFrame(self._var_grid, fg_color="transparent")
            f.grid(row=r, column=col, padx=6, pady=4, sticky="ew")
            self._var_grid.grid_columnconfigure(col, weight=1)
            ctk.CTkLabel(f, text=month, font=font_body(), anchor="w").pack(anchor="w")
            e = ctk.CTkEntry(f, font=font_body(), width=90)
            # pre-fill from existing if editing
            saved_amt = existing_months.get(month, {}).get("amount", "")
            if not saved_amt and self._existing:
                saved_amt = self._existing.get("monthly_amount", "")
            e.insert(0, str(saved_amt or ""))
            e.pack(fill="x")
            self._per_month_entries[month] = e

    def _on_type_change(self, value):
        is_variable = value in VARIABLE_TYPES or value == "Variable"
        if is_variable:
            self.var_panel.grid()
            self.amt_entry.configure(state="disabled",
                                     placeholder_text="Défini mois par mois")
        else:
            self.var_panel.grid_remove()
            self.amt_entry.configure(state="normal", placeholder_text="")

    def _save(self):
        name  = self.name_entry.get().strip()
        etype = self.type_var.get()
        year  = self.year_menu.get()
        notes = self.notes_entry.get().strip()

        if not name:
            ToastNotification(self, "Le nom de la dépense est obligatoire.", success=False); return
        if not etype:
            ToastNotification(self, "Le type est obligatoire.", success=False); return

        is_variable = etype in VARIABLE_TYPES or etype == "Variable"

        # Collect amounts
        if is_variable:
            per_month = {}
            for month, entry in self._per_month_entries.items():
                try: per_month[month] = float(entry.get().strip() or 0)
                except ValueError: per_month[month] = 0.0
            monthly_amount = sum(per_month.values()) / max(len(per_month), 1)
        else:
            amt_str = self.amt_entry.get().strip()
            if not amt_str:
                ToastNotification(self, "Le montant mensuel est obligatoire.", success=False); return
            try:    monthly_amount = float(amt_str)
            except ValueError:
                ToastNotification(self, "Le montant doit être un nombre.", success=False); return
            per_month = None

        if self.is_edit:
            Expense.update_definition(self.expense_id, name=name, expense_type=etype,
                                       monthly_amount=monthly_amount, notes=notes)
            # Update per-month amounts if variable
            if per_month:
                for month, amt in per_month.items():
                    Expense.set_month_amount(self.expense_id, month, amt)
            ToastNotification(self, "Dépense modifiée.", success=True)
        else:
            Expense.create(name, etype, year, monthly_amount, notes,
                           per_month_amounts=per_month if per_month else None)
            ToastNotification(self, f"Dépense « {name} » créée avec 12 mois.", success=True)

        if self.on_save: self.on_save()
        self.destroy()
