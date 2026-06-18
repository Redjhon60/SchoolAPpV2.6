"""
Liste des Dépenses Page
========================
One row per expense definition.  Shows name, type, year, monthly amount
and payment progress (X / 12 mois payés).
Clicking a row opens ExpenseDetailDialog for month-by-month payment.
"""
import customtkinter as ctk
from tkinter import ttk

from utils.theme import COLORS, font_title, font_body, font_subtitle, font_button
from models.expense import Expense, EXPENSE_MONTHS, FIXED_TYPES, VARIABLE_TYPES
from database.db_manager import DatabaseManager
from views.widgets import ToastNotification, ConfirmDialog

PAGE_SIZE = 20

TABLE_COLS = [
    ("expense_name",   "Dépense",          160),
    ("expense_type",   "Type",             100),
    ("annee_scolaire", "Année",             90),
    ("monthly_amount", "Montant/mois",      100),
    ("progress",       "Progression",       130),
    ("paid_total",     "Total Payé (DH)",   110),
]


class ListeDepensesPage(ctk.CTkFrame):

    def __init__(self, master, **kwargs):
        super().__init__(master, fg_color=("#F8FAFC", "#0F172A"), **kwargs)
        self.db          = DatabaseManager()
        self.school_year = self.db.get_setting("current_school_year", "2025/2026")
        self.search_var  = ctk.StringVar()
        self.type_var    = ctk.StringVar(value="Tous")
        self.year_var    = ctk.StringVar(value=self.school_year)
        self.all_rows    = []
        self.current_page = 1
        self.sort_col    = "expense_name"
        self.sort_rev    = False

        self._build_header()
        self._build_toolbar()
        self._build_summary()
        self._build_table()
        self._build_pagination()
        self.refresh()

    # ── Header ────────────────────────────────────────────────────────
    def _build_header(self):
        h = ctk.CTkFrame(self, fg_color="transparent")
        h.pack(fill="x", padx=25, pady=(20,5))
        ctk.CTkLabel(h, text="📋 Gestion des Dépenses", font=font_title()).pack(side="left")

    # ── Toolbar ───────────────────────────────────────────────────────
    def _build_toolbar(self):
        bar = ctk.CTkFrame(self, fg_color=("white", COLORS["card_dark"]),
                             corner_radius=12, border_width=1,
                             border_color=("#E2E8F0", COLORS["border_dark"]))
        bar.pack(fill="x", padx=25, pady=10)

        r1 = ctk.CTkFrame(bar, fg_color="transparent")
        r1.pack(fill="x", padx=15, pady=(12,6))

        self.search_entry = ctk.CTkEntry(
            r1, placeholder_text="🔍 Rechercher dépense…",
            textvariable=self.search_var, width=260, font=font_body())
        self.search_entry.pack(side="left", padx=(0,10))
        self.search_var.trace_add("write", lambda *_: self.refresh())

        all_types = ["Tous"] + FIXED_TYPES + VARIABLE_TYPES
        self.type_menu = ctk.CTkOptionMenu(
            r1, values=all_types, variable=self.type_var,
            command=lambda _: self.refresh(),
            fg_color=COLORS["primary"], button_color=COLORS["primary_hover"], width=160)
        self.type_menu.pack(side="left", padx=6)

        sy = self.db.get_setting("current_school_year","2025/2026")
        ny = self.db.get_setting("next_school_year","2026/2027")
        self.year_menu = ctk.CTkOptionMenu(
            r1, values=["Toutes", sy, ny], variable=self.year_var,
            command=lambda _: self.refresh(),
            fg_color=COLORS["primary"], button_color=COLORS["primary_hover"], width=130)
        self.year_menu.pack(side="left", padx=6)

        r2 = ctk.CTkFrame(bar, fg_color="transparent")
        r2.pack(fill="x", padx=15, pady=(0,12))

        for text, fg, hov, cmd, w in [
            ("➕ Nouvelle Dépense", COLORS["success"],   "#16A34A",            self._add,     160),
            ("🔄 Rafraîchir",       "gray",              "#475569",            self.refresh,  120),
        ]:
            ctk.CTkButton(r2, text=text, font=font_button(), fg_color=fg,
                           hover_color=hov, command=cmd, width=w).pack(side="left", padx=5)

        self.count_label = ctk.CTkLabel(r2, text="", font=font_body())
        self.count_label.pack(side="right", padx=10)

    # ── Summary strip ─────────────────────────────────────────────────
    def _build_summary(self):
        self._sum_frame = ctk.CTkFrame(
            self, fg_color=("white", COLORS["card_dark"]), corner_radius=10,
            border_width=1, border_color=("#E2E8F0", COLORS["border_dark"]))
        self._sum_frame.pack(fill="x", padx=25, pady=(0,8))
        inner = ctk.CTkFrame(self._sum_frame, fg_color="transparent")
        inner.pack(fill="x", padx=18, pady=10)
        for i in range(3): inner.grid_columnconfigure(i, weight=1)

        self._kpi_paid   = self._kpi(inner, "Total Payé (DH)",   "0",    COLORS["success"], 0)
        self._kpi_unpaid = self._kpi(inner, "Total Restant (DH)","0",    COLORS["danger"],  1)
        self._kpi_count  = self._kpi(inner, "Mois Impayés",      "0",    COLORS["warning"], 2)

    def _kpi(self, p, title, val, color, col):
        f = ctk.CTkFrame(p, fg_color="transparent")
        f.grid(row=0, column=col, sticky="ew", padx=10)
        vl = ctk.CTkLabel(f, text=val,
                           font=ctk.CTkFont(size=20, weight="bold"), text_color=color)
        vl.pack(anchor="w")
        ctk.CTkLabel(f, text=title, font=font_body(),
                     text_color=("#64748B","#94A3B8")).pack(anchor="w")
        return vl

    # ── Table ─────────────────────────────────────────────────────────
    def _build_table(self):
        card = ctk.CTkFrame(self, fg_color=("white", COLORS["card_dark"]),
                             corner_radius=12, border_width=1,
                             border_color=("#E2E8F0", COLORS["border_dark"]))
        card.pack(fill="both", expand=True, padx=25, pady=10)

        style = ttk.Style(); style.theme_use("clam")
        style.configure("Dep.Treeview", background="#FFFFFF", foreground="#1E293B",
                         rowheight=34, fieldbackground="#FFFFFF", borderwidth=0,
                         font=("Segoe UI",10))
        style.configure("Dep.Treeview.Heading", background="#7C3AED", foreground="white",
                         font=("Segoe UI",10,"bold"), relief="flat")
        style.map("Dep.Treeview", background=[("selected","#EDE9FE")],
                  foreground=[("selected","#1E293B")])
        style.map("Dep.Treeview.Heading", background=[("active","#6D28D9")])

        tf = ctk.CTkFrame(card, fg_color="transparent")
        tf.pack(fill="both", expand=True, padx=12, pady=12)

        cols = [c[0] for c in TABLE_COLS] + ["actions"]
        self.tree = ttk.Treeview(tf, columns=cols, show="headings",
                                  style="Dep.Treeview", selectmode="browse")
        for key, lbl, w in TABLE_COLS:
            self.tree.heading(key, text=lbl, command=lambda k=key: self._sort(k))
            self.tree.column(key, width=w, anchor="center")
        self.tree.heading("actions", text="Actions")
        self.tree.column("actions", width=200, anchor="center")

        vsb = ttk.Scrollbar(tf, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        self.tree.bind("<Double-1>", lambda e: self._open_detail(e))
        self.tree.bind("<Button-1>", self._on_click)

    # ── Pagination ────────────────────────────────────────────────────
    def _build_pagination(self):
        pf = ctk.CTkFrame(self, fg_color="transparent")
        pf.pack(fill="x", padx=25, pady=(0,15))
        self.prev_btn = ctk.CTkButton(pf, text="◀ Précédent", width=110,
                                       fg_color=COLORS["secondary"],
                                       hover_color=COLORS["primary_hover"],
                                       command=self._prev_page)
        self.prev_btn.pack(side="left", padx=5)
        self.page_label = ctk.CTkLabel(pf, text="Page 1/1", font=font_body())
        self.page_label.pack(side="left", padx=15)
        self.next_btn = ctk.CTkButton(pf, text="Suivant ▶", width=110,
                                       fg_color=COLORS["secondary"],
                                       hover_color=COLORS["primary_hover"],
                                       command=self._next_page)
        self.next_btn.pack(side="left", padx=5)

    # ── Data ──────────────────────────────────────────────────────────
    def refresh(self):
        year  = self.year_var.get() if self.year_var.get() != "Toutes" else None
        etype = self.type_var.get() if self.type_var.get() != "Tous"   else None
        srch  = self.search_var.get().strip() or None

        raw = Expense.get_all(annee_scolaire=year, expense_type=etype, search=srch)

        # Enrich with computed columns
        self.all_rows = []
        for e in raw:
            paid_c  = Expense.paid_count(e["id"])
            total_c = Expense.total_months_count(e["id"])
            months  = Expense.get_months(e["id"])
            paid_amt = sum(m["amount"] for m in months.values() if m["status"]=="Paid")
            row = dict(e)
            row["progress"]   = f"{paid_c} / {total_c} mois"
            row["paid_total"] = paid_amt
            self.all_rows.append(row)

        self._sort_rows()
        self.current_page = 1
        self._render_page()
        self._update_summary()

    def _update_summary(self):
        year = self.year_var.get() if self.year_var.get() != "Toutes" else None
        paid   = Expense.total_paid_amount(annee_scolaire=year)
        total  = Expense.total_expected_amount(annee_scolaire=year)
        unpaid_count = Expense.count_unpaid_months(annee_scolaire=year)
        self._kpi_paid.configure(text=f"{paid:,.0f}")
        self._kpi_unpaid.configure(text=f"{total-paid:,.0f}")
        self._kpi_count.configure(text=str(unpaid_count))

    def _sort(self, col):
        self.sort_rev = not self.sort_rev if self.sort_col == col else False
        self.sort_col = col
        self._sort_rows(); self.current_page = 1; self._render_page()

    def _sort_rows(self):
        col = self.sort_col
        self.all_rows.sort(
            key=lambda r: (float(r.get(col) or 0) if col in ("monthly_amount","paid_total")
                           else str(r.get(col) or "").lower()),
            reverse=self.sort_rev)

    def _render_page(self):
        for item in self.tree.get_children(): self.tree.delete(item)
        total = len(self.all_rows)
        tp    = max((total+PAGE_SIZE-1)//PAGE_SIZE, 1)
        if self.current_page > tp: self.current_page = tp
        start = (self.current_page-1)*PAGE_SIZE

        for row in self.all_rows[start:start+PAGE_SIZE]:
            self.tree.insert("","end", iid=str(row["id"]), values=(
                row["expense_name"],
                row["expense_type"],
                row["annee_scolaire"],
                f"{row.get('monthly_amount',0):,.0f} DH",
                row["progress"],
                f"{row['paid_total']:,.0f} DH",
                "💳 Payer   ✏️ Éditer   🗑️ Supprimer",
            ))

        self.page_label.configure(text=f"Page {self.current_page}/{tp}")
        self.count_label.configure(text=f"Total: {total} dépense(s)")
        self.prev_btn.configure(state="normal" if self.current_page > 1 else "disabled")
        self.next_btn.configure(state="normal" if self.current_page < tp else "disabled")

    def _prev_page(self):
        if self.current_page > 1: self.current_page -= 1; self._render_page()

    def _next_page(self):
        tp = max((len(self.all_rows)+PAGE_SIZE-1)//PAGE_SIZE, 1)
        if self.current_page < tp: self.current_page += 1; self._render_page()

    # ── Interactions ──────────────────────────────────────────────────
    def _open_detail(self, event=None, expense_id=None):
        if expense_id is None:
            item = self.tree.focus()
            if not item: return
            expense_id = int(item)
        from views.pay_expense_dialog import ExpenseDetailDialog
        ExpenseDetailDialog(self, expense_id, on_change=self._on_change)

    def _on_click(self, event):
        region = self.tree.identify_region(event.x, event.y)
        if region != "cell": return
        item   = self.tree.identify_row(event.y)
        column = self.tree.identify_column(event.x)
        if not item: return
        col_idx = int(column.replace("#","")) - 1
        if col_idx < len(TABLE_COLS): return   # not in actions column
        bbox = self.tree.bbox(item, column)
        if not bbox: return
        rel_x = event.x - bbox[0]
        third = bbox[2] / 3
        eid = int(item)
        if   rel_x < third:       self._open_detail(expense_id=eid)
        elif rel_x < 2*third:     self._edit(eid)
        else:                      self._delete(eid)

    def _add(self):
        from views.expense_form_dialog import ExpenseFormDialog
        ExpenseFormDialog(self, on_save=self._on_change)

    def _edit(self, eid):
        from views.expense_form_dialog import ExpenseFormDialog
        ExpenseFormDialog(self, expense_id=eid, on_save=self._on_change)

    def _delete(self, eid):
        exp = Expense.get_by_id(eid)
        if not exp: return
        def do():
            Expense.delete(eid)
            ToastNotification(self, f"Dépense « {exp['expense_name']} » supprimée.", success=True)
            self._on_change()
        ConfirmDialog(self, title="Supprimer la dépense",
                       message=f"Supprimer « {exp['expense_name']} » et tout son historique ?",
                       on_confirm=do)

    def _on_change(self):
        self.refresh()
        try:
            app = self.winfo_toplevel()
            if hasattr(app,"pages") and "dashboard" in app.pages:
                app.pages["dashboard"].refresh()
        except Exception: pass
