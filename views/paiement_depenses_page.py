"""
Paiement Dépenses Page
========================
Quick-pay view: shows all expense definitions with unpaid months.
Clicking "💳 Payer" opens ExpenseDetailDialog directly.
Also shows full payment history in a second tab.
"""
import customtkinter as ctk
from tkinter import ttk

from utils.theme import COLORS, font_title, font_body, font_subtitle, font_button
from models.expense import Expense, ExpensePayment, EXPENSE_MONTHS
from database.db_manager import DatabaseManager
from views.widgets import ToastNotification

PAGE_SIZE = 20


class PaiementDepensesPage(ctk.CTkFrame):

    def __init__(self, master, **kwargs):
        super().__init__(master, fg_color=("#F8FAFC","#0F172A"), **kwargs)
        self.db          = DatabaseManager()
        self.school_year = self.db.get_setting("current_school_year","2025/2026")
        self.active_tab  = "unpaid"
        self.all_rows    = []
        self.current_page = 1
        self.search_var  = ctk.StringVar()

        self._build_header()
        self._build_tabs()
        self._build_summary_strip()
        self._build_toolbar()
        self._build_table()
        self._build_pagination()
        self.refresh()

    # ── Header ────────────────────────────────────────────────────────
    def _build_header(self):
        h = ctk.CTkFrame(self, fg_color="transparent")
        h.pack(fill="x", padx=25, pady=(20,5))
        ctk.CTkLabel(h, text="💳 Paiement des Dépenses", font=font_title()).pack(side="left")
        ctk.CTkButton(h, text="➕ Nouvelle Dépense", font=font_button(),
                       fg_color=COLORS["success"], hover_color="#16A34A",
                       command=self._add_expense, width=160).pack(side="right")

    # ── Tabs ──────────────────────────────────────────────────────────
    def _build_tabs(self):
        tf = ctk.CTkFrame(self, fg_color=("white",COLORS["card_dark"]), corner_radius=10,
                           border_width=1, border_color=("#E2E8F0",COLORS["border_dark"]))
        tf.pack(fill="x", padx=25, pady=(0,8))
        inner = ctk.CTkFrame(tf, fg_color="transparent")
        inner.pack(padx=10, pady=8, anchor="w")

        self.tab_unpaid = ctk.CTkButton(
            inner, text="❌ Mois Impayés", font=font_button(), width=170,
            fg_color=COLORS["danger"], hover_color="#B91C1C",
            command=lambda: self._switch("unpaid"))
        self.tab_unpaid.pack(side="left", padx=5)

        self.tab_history = ctk.CTkButton(
            inner, text="📋 Historique Paiements", font=font_button(), width=190,
            fg_color="gray", hover_color="#475569",
            command=lambda: self._switch("history"))
        self.tab_history.pack(side="left", padx=5)

    def _switch(self, tab):
        self.active_tab = tab; self.current_page = 1
        self.tab_unpaid.configure(fg_color=COLORS["danger"] if tab=="unpaid" else "gray")
        self.tab_history.configure(fg_color=COLORS["primary"] if tab=="history" else "gray")
        self.refresh()

    # ── Summary strip ─────────────────────────────────────────────────
    def _build_summary_strip(self):
        sf = ctk.CTkFrame(self, fg_color=("white",COLORS["card_dark"]), corner_radius=10,
                           border_width=1, border_color=("#E2E8F0",COLORS["border_dark"]))
        sf.pack(fill="x", padx=25, pady=(0,8))
        inner = ctk.CTkFrame(sf, fg_color="transparent")
        inner.pack(fill="x", padx=18, pady=10)
        for i in range(3): inner.grid_columnconfigure(i, weight=1)
        self._s_unpaid_months = self._kpi(inner,"Mois Impayés","0",COLORS["danger"],0)
        self._s_unpaid_amount = self._kpi(inner,"Montant Restant (DH)","0",COLORS["warning"],1)
        self._s_paid_amount   = self._kpi(inner,"Total Payé (DH)","0",COLORS["success"],2)

    def _kpi(self, p, title, val, color, col):
        f = ctk.CTkFrame(p, fg_color="transparent")
        f.grid(row=0, column=col, sticky="ew", padx=10)
        vl = ctk.CTkLabel(f, text=val, font=ctk.CTkFont(size=20,weight="bold"),
                           text_color=color)
        vl.pack(anchor="w")
        ctk.CTkLabel(f, text=title, font=font_body(),
                     text_color=("#64748B","#94A3B8")).pack(anchor="w")
        return vl

    # ── Toolbar ───────────────────────────────────────────────────────
    def _build_toolbar(self):
        bar = ctk.CTkFrame(self, fg_color=("white",COLORS["card_dark"]), corner_radius=10,
                            border_width=1, border_color=("#E2E8F0",COLORS["border_dark"]))
        bar.pack(fill="x", padx=25, pady=(0,8))
        inner = ctk.CTkFrame(bar, fg_color="transparent")
        inner.pack(fill="x", padx=15, pady=10)
        self.search_entry = ctk.CTkEntry(
            inner, placeholder_text="🔍 Rechercher…",
            textvariable=self.search_var, width=250, font=font_body())
        self.search_entry.pack(side="left", padx=(0,10))
        self.search_var.trace_add("write", lambda *_: self.refresh())
        ctk.CTkButton(inner, text="🔄", width=36,
                       fg_color=COLORS["secondary"], hover_color=COLORS["primary_hover"],
                       command=self.refresh).pack(side="left", padx=5)
        self.count_label = ctk.CTkLabel(inner, text="", font=font_body())
        self.count_label.pack(side="right", padx=10)

    # ── Table ─────────────────────────────────────────────────────────
    def _build_table(self):
        self._table_card = ctk.CTkFrame(
            self, fg_color=("white",COLORS["card_dark"]), corner_radius=12,
            border_width=1, border_color=("#E2E8F0",COLORS["border_dark"]))
        self._table_card.pack(fill="both", expand=True, padx=25, pady=5)
        self._tf = ctk.CTkFrame(self._table_card, fg_color="transparent")
        self._tf.pack(fill="both", expand=True, padx=12, pady=12)
        style = ttk.Style(); style.theme_use("clam")
        style.configure("DepPay.Treeview", background="#FFFFFF", foreground="#1E293B",
                         rowheight=32, fieldbackground="#FFFFFF", borderwidth=0,
                         font=("Segoe UI",10))
        style.configure("DepPay.Treeview.Heading", background="#7C3AED", foreground="white",
                         font=("Segoe UI",10,"bold"), relief="flat")
        style.map("DepPay.Treeview", background=[("selected","#EDE9FE")],
                  foreground=[("selected","#1E293B")])
        self._rebuild_tree()

    def _rebuild_tree(self):
        for w in self._tf.winfo_children(): w.destroy()
        if self.active_tab == "unpaid":
            cols = ["expense_name","expense_type","annee_scolaire",
                    "monthly_amount","next_month","actions"]
            hdrs = [("Dépense",160),("Type",100),("Année",90),
                    ("Montant/mois",100),("Prochain mois",130),("",130)]
            self.tree = ttk.Treeview(self._tf, columns=cols, show="headings",
                                      style="DepPay.Treeview", selectmode="browse")
            for col,(lbl,w) in zip(cols,hdrs):
                self.tree.heading(col, text=lbl); self.tree.column(col, width=w, anchor="center")
            self.tree.tag_configure("unpaid", foreground=COLORS["danger"])
            self.tree.bind("<Button-1>", self._on_click)
        else:
            cols = ["expense_name","month","amount_paid","payment_date","receipt_number","notes"]
            hdrs = [("Dépense",150),("Mois",95),("Montant",95),
                    ("Date",95),("N° Reçu",130),("Notes",150)]
            self.tree = ttk.Treeview(self._tf, columns=cols, show="headings",
                                      style="DepPay.Treeview", selectmode="browse")
            for col,(lbl,w) in zip(cols,hdrs):
                self.tree.heading(col, text=lbl); self.tree.column(col, width=w, anchor="center")

        vsb = ttk.Scrollbar(self._tf, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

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
        # Update summary
        paid   = Expense.total_paid_amount(annee_scolaire=self.school_year)
        total  = Expense.total_expected_amount(annee_scolaire=self.school_year)
        unp_c  = Expense.count_unpaid_months(annee_scolaire=self.school_year)
        self._s_paid_amount.configure(text=f"{paid:,.0f}")
        self._s_unpaid_amount.configure(text=f"{total-paid:,.0f}")
        self._s_unpaid_months.configure(text=str(unp_c))

        srch = self.search_var.get().strip().lower()
        self._rebuild_tree()

        if self.active_tab == "unpaid":
            exps = Expense.get_all(annee_scolaire=self.school_year)
            rows = []
            for e in exps:
                nm, nm_id, amt = Expense.get_next_unpaid_month(e["id"])
                if nm is None: continue   # fully paid — skip
                row = dict(e)
                row["next_month"] = nm
                row["nm_id"]      = nm_id
                row["nm_amount"]  = amt
                rows.append(row)
            if srch:
                rows = [r for r in rows if srch in r["expense_name"].lower()
                        or srch in r["expense_type"].lower()]
            self.all_rows = rows
        else:
            history = ExpensePayment.get_history()
            if srch:
                history = [h for h in history if srch in h.get("expense_name","").lower()]
            self.all_rows = history

        self.current_page = 1
        self._render_page()

    def _render_page(self):
        if not hasattr(self,"tree"): return
        for item in self.tree.get_children(): self.tree.delete(item)
        total = len(self.all_rows)
        tp    = max((total+PAGE_SIZE-1)//PAGE_SIZE, 1)
        if self.current_page > tp: self.current_page = tp
        start = (self.current_page-1)*PAGE_SIZE

        if self.active_tab == "unpaid":
            for row in self.all_rows[start:start+PAGE_SIZE]:
                self.tree.insert("","end", iid=str(row["id"]), tags=("unpaid",), values=(
                    row["expense_name"], row["expense_type"], row["annee_scolaire"],
                    f"{row.get('monthly_amount',0):,.0f} DH",
                    row["next_month"],
                    "💳 Payer",
                ))
        else:
            for row in self.all_rows[start:start+PAGE_SIZE]:
                self.tree.insert("","end", values=(
                    row.get("expense_name",""),
                    row.get("month",""),
                    f"{row.get('amount_paid',0):,.0f} DH",
                    row.get("payment_date",""),
                    row.get("receipt_number",""),
                    row.get("notes","") or "",
                ))

        self.page_label.configure(text=f"Page {self.current_page}/{tp}")
        self.count_label.configure(text=f"{total} enregistrement(s)")
        self.prev_btn.configure(state="normal" if self.current_page > 1 else "disabled")
        self.next_btn.configure(state="normal" if self.current_page < tp else "disabled")

    def _prev_page(self):
        if self.current_page > 1: self.current_page -= 1; self._render_page()

    def _next_page(self):
        tp = max((len(self.all_rows)+PAGE_SIZE-1)//PAGE_SIZE, 1)
        if self.current_page < tp: self.current_page += 1; self._render_page()

    # ── Interactions ──────────────────────────────────────────────────
    def _on_click(self, event):
        region = self.tree.identify_region(event.x, event.y)
        if region != "cell": return
        item = self.tree.identify_row(event.y)
        if not item: return
        from views.pay_expense_dialog import ExpenseDetailDialog
        ExpenseDetailDialog(self, int(item), on_change=self._on_change)

    def _add_expense(self):
        from views.expense_form_dialog import ExpenseFormDialog
        ExpenseFormDialog(self, on_save=self._on_change)

    def _on_change(self):
        self.refresh()
        try:
            app = self.winfo_toplevel()
            if hasattr(app,"pages") and "dashboard" in app.pages:
                app.pages["dashboard"].refresh()
        except Exception: pass
