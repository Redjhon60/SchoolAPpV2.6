"""
Expense Detail & Payment Dialog
================================
Mirrors PaymentStudentDetailDialog exactly:
- Shows expense info card
- Shows 12 month-status chips (green=Paid, red=Unpaid)
- Auto-suggests the first unpaid month
- Payment form pre-filled with amount + suggested month
- Generates PDF receipt + auto-prints on save
- Refreshes history table in-place after each payment
"""
import customtkinter as ctk
from tkinter import ttk
from datetime import datetime
import os

from utils.theme import COLORS, font_title, font_subtitle, font_body, font_button
from models.expense import Expense, ExpensePayment, EXPENSE_MONTHS
from database.db_manager import DatabaseManager
from views.widgets import ToastNotification, LoadingSpinner


class ExpenseDetailDialog(ctk.CTkToplevel):

    def __init__(self, master, expense_id, on_change=None):
        super().__init__(master)
        self.expense_id = expense_id
        self.on_change  = on_change
        self.db         = DatabaseManager()
        self.amount_var = ctk.StringVar()

        self.expense = Expense.get_by_id(expense_id)
        if not self.expense:
            ctk.CTkLabel(self, text="Dépense introuvable.").pack(pady=40)
            return

        self.title(f"Dépense – {self.expense['expense_name']}")
        self.geometry("780x840")
        self.minsize(660, 640)
        self.grab_set()
        self.transient(master)

        self._minimized = False
        self._build_header()
        self._center(master)
        self.after(60, self._build_body)   # deferred for Windows render fix

    # ── layout helpers ────────────────────────────────────────────────
    def _center(self, m):
        self.update_idletasks()
        x = m.winfo_x() + m.winfo_width()//2  - self.winfo_width()//2
        y = m.winfo_y() + m.winfo_height()//2 - self.winfo_height()//2
        self.geometry(f"+{x}+{y}")

    def _card(self, p):
        return ctk.CTkFrame(p, fg_color=("white", COLORS["card_dark"]),
                             corner_radius=14, border_width=1,
                             border_color=("#E2E8F0", COLORS["border_dark"]))

    def _logo_path(self):
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for n in ("logo.jpeg","logo.jpg","logo.png"):
            p = os.path.join(base,"assets","icons",n)
            if os.path.exists(p): return p
        return None

    # ── Header (built immediately, lightweight) ────────────────────────
    def _build_header(self):
        e   = self.expense
        hdr = ctk.CTkFrame(self, fg_color=COLORS["primary"], corner_radius=0, height=82)
        hdr.pack(fill="x"); hdr.pack_propagate(False)

        logo = self._logo_path()
        if logo:
            try:
                from PIL import Image
                from customtkinter import CTkImage
                img = Image.open(logo).convert("RGBA"); img.thumbnail((52,52))
                self._lg = CTkImage(light_image=img, dark_image=img, size=(52,52))
                ctk.CTkLabel(hdr, image=self._lg, text="").pack(side="left", padx=(12,8), pady=12)
            except Exception: pass

        nc = ctk.CTkFrame(hdr, fg_color="transparent")
        nc.pack(side="left", fill="y", padx=4, pady=10)
        ctk.CTkLabel(nc, text=e["expense_name"],
                      font=font_title(), text_color="white").pack(anchor="w")
        ctk.CTkLabel(nc, text=f"{e['expense_type']}  •  {e['annee_scolaire']}  "
                               f"•  {e.get('monthly_amount',0):.0f} DH/mois",
                      font=font_body(), text_color="#CBD5E1").pack(anchor="w")

        ctrl = ctk.CTkFrame(hdr, fg_color="transparent")
        ctrl.pack(side="right", padx=12, pady=12)
        ctk.CTkButton(ctrl, text="—", width=36, height=36, corner_radius=8,
                       fg_color=COLORS["primary_hover"], hover_color=COLORS["secondary"],
                       text_color="white", font=ctk.CTkFont(size=16, weight="bold"),
                       command=self._toggle_minimize).pack(side="left", padx=4)
        ctk.CTkButton(ctrl, text="✕", width=36, height=36, corner_radius=8,
                       fg_color=COLORS["danger"], hover_color="#B91C1C",
                       text_color="white", font=ctk.CTkFont(size=13, weight="bold"),
                       command=self.destroy).pack(side="left", padx=4)

    def _toggle_minimize(self):
        if self._minimized:
            if hasattr(self, "body"): self.body.pack(fill="both", expand=True, padx=18, pady=(0,12))
            self.geometry("780x840"); self._minimized = False
        else:
            if hasattr(self, "body"): self.body.pack_forget()
            self.geometry("780x84"); self._minimized = True

    # ── Body (deferred) ───────────────────────────────────────────────
    def _build_body(self):
        self.body = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.body.pack(fill="both", expand=True, padx=18, pady=(0,12))
        self._build_info_section()
        self._build_month_chips_section()
        self._build_payment_form_section()
        self._build_history_section()
        self.update_idletasks()

    # ── Info card ─────────────────────────────────────────────────────
    def _build_info_section(self):
        e    = self.expense
        card = self._card(self.body)
        card.pack(fill="x", pady=8)
        ctk.CTkLabel(card, text="ℹ️ Informations", font=font_subtitle()).pack(
            anchor="w", padx=18, pady=(14,4))
        g = ctk.CTkFrame(card, fg_color="transparent")
        g.pack(fill="x", padx=18, pady=(0,14))
        for i in range(3): g.grid_columnconfigure(i, weight=1)

        paid_c = Expense.paid_count(e["id"])
        total_c = Expense.total_months_count(e["id"])
        fields = [
            ("Dépense",        e["expense_name"]),
            ("Type",           e["expense_type"]),
            ("Année scolaire", e["annee_scolaire"]),
            ("Montant mensuel",f"{e.get('monthly_amount',0):.0f} DH"),
            ("Progression",    f"{paid_c} / {total_c} mois payés"),
            ("Notes",          e.get("notes","") or "-"),
        ]
        for idx, (lbl, val) in enumerate(fields):
            r, col = divmod(idx, 3)
            f = ctk.CTkFrame(g, fg_color="transparent")
            f.grid(row=r, column=col, sticky="w", padx=8, pady=5)
            ctk.CTkLabel(f, text=lbl, font=font_body(),
                          text_color=("#64748B","#94A3B8")).pack(anchor="w")
            ctk.CTkLabel(f, text=str(val), font=font_subtitle()).pack(anchor="w")

    # ── Month status chips ─────────────────────────────────────────────
    def _build_month_chips_section(self):
        self._chips_card = self._card(self.body)
        self._chips_card.pack(fill="x", pady=8)
        ctk.CTkLabel(self._chips_card, text="📅 Statut Mensuel", font=font_subtitle()).pack(
            anchor="w", padx=18, pady=(14,4))
        self._chips_row = ctk.CTkFrame(self._chips_card, fg_color="transparent")
        self._chips_row.pack(fill="x", padx=18, pady=(0,4))
        self._suggestion_lbl = ctk.CTkLabel(self._chips_card, text="", font=font_body())
        self._suggestion_lbl.pack(anchor="w", padx=18, pady=(0,12))
        self._refresh_chips()

    def _refresh_chips(self):
        for w in self._chips_row.winfo_children(): w.destroy()
        months_data = Expense.get_months(self.expense_id)
        next_month, _, _ = Expense.get_next_unpaid_month(self.expense_id)

        # Display in 2 rows of 6
        for i, month in enumerate(EXPENSE_MONTHS):
            m      = months_data.get(month, {})
            paid   = m.get("status") == "Paid"
            color  = COLORS["success"] if paid else COLORS["danger"]
            lbl    = "Payé" if paid else "Impayé"
            amt    = m.get("amount", 0)

            r, col = divmod(i, 6)
            chip   = ctk.CTkFrame(self._chips_row, fg_color=color,
                                   corner_radius=8, width=100, height=62)
            chip.grid(row=r, column=col, padx=3, pady=3, sticky="nsew")
            chip.grid_propagate(False)
            self._chips_row.grid_columnconfigure(col, weight=1)

            ctk.CTkLabel(chip, text=month[:4], font=font_body(), text_color="white").pack(pady=(7,0))
            ctk.CTkLabel(chip, text=f"{amt:.0f} DH", font=ctk.CTkFont(size=9),
                          text_color="white").pack()
            ctk.CTkLabel(chip, text=lbl, font=ctk.CTkFont(size=8),
                          text_color="white").pack()

        if next_month:
            self._suggestion_lbl.configure(
                text=f"💡 Prochain mois suggéré : {next_month}",
                text_color=COLORS["warning"])
            if hasattr(self, "month_menu"):
                self.month_menu.set(next_month)
        else:
            self._suggestion_lbl.configure(
                text="✅ Tous les mois sont payés.",
                text_color=COLORS["success"])

    # ── Payment form ───────────────────────────────────────────────────
    def _build_payment_form_section(self):
        card = self._card(self.body)
        card.pack(fill="x", pady=8)
        ctk.CTkLabel(card, text="💳 Payer un Mois", font=font_subtitle()).pack(
            anchor="w", padx=18, pady=(14,4))

        next_month, _, next_amt = Expense.get_next_unpaid_month(self.expense_id)
        self.amount_var.set(f"{next_amt:.0f}" if next_amt else "0")

        form = ctk.CTkFrame(card, fg_color="transparent")
        form.pack(fill="x", padx=18, pady=(0,8))
        form.grid_columnconfigure(0, weight=1)
        form.grid_columnconfigure(1, weight=1)

        # Month selector
        f1 = ctk.CTkFrame(form, fg_color="transparent")
        f1.grid(row=0, column=0, sticky="ew", padx=6, pady=5)
        ctk.CTkLabel(f1, text="Mois à payer", font=font_body(), anchor="w").pack(anchor="w")
        self.month_menu = ctk.CTkOptionMenu(
            f1, values=list(EXPENSE_MONTHS),
            fg_color=COLORS["primary"], button_color=COLORS["primary_hover"],
            command=self._on_month_selected,
        )
        self.month_menu.set(next_month if next_month else EXPENSE_MONTHS[0])
        self.month_menu.pack(fill="x", pady=(2,0))

        # Amount
        f2 = ctk.CTkFrame(form, fg_color="transparent")
        f2.grid(row=0, column=1, sticky="ew", padx=6, pady=5)
        ctk.CTkLabel(f2, text="Montant payé (DH)", font=font_body(), anchor="w").pack(anchor="w")
        ctk.CTkEntry(f2, textvariable=self.amount_var, font=font_body()).pack(fill="x", pady=(2,0))

        # Date
        f3 = ctk.CTkFrame(form, fg_color="transparent")
        f3.grid(row=1, column=0, sticky="ew", padx=6, pady=5)
        ctk.CTkLabel(f3, text="Date de paiement (AAAA-MM-JJ)", font=font_body(), anchor="w").pack(anchor="w")
        self.date_entry = ctk.CTkEntry(f3, font=font_body())
        self.date_entry.insert(0, datetime.now().strftime("%Y-%m-%d"))
        self.date_entry.pack(fill="x", pady=(2,0))

        # Notes
        f4 = ctk.CTkFrame(form, fg_color="transparent")
        f4.grid(row=1, column=1, sticky="ew", padx=6, pady=5)
        ctk.CTkLabel(f4, text="Notes", font=font_body(), anchor="w").pack(anchor="w")
        self.notes_entry = ctk.CTkEntry(f4, font=font_body())
        self.notes_entry.pack(fill="x", pady=(2,0))

        ctk.CTkButton(
            card, text="💾 Enregistrer le Paiement", font=font_button(), height=44,
            fg_color=COLORS["success"], hover_color="#16A34A",
            command=self._save_payment,
        ).pack(fill="x", padx=18, pady=(4,16))

    def _on_month_selected(self, month):
        """When user manually picks a month, pre-fill its amount."""
        months_data = Expense.get_months(self.expense_id)
        amt = months_data.get(month, {}).get("amount", self.expense.get("monthly_amount", 0))
        self.amount_var.set(f"{amt:.0f}")

    # ── Payment history ────────────────────────────────────────────────
    def _build_history_section(self):
        self._hist_card = self._card(self.body)
        self._hist_card.pack(fill="x", pady=8)
        ctk.CTkLabel(self._hist_card, text="🧾 Historique des paiements",
                      font=font_subtitle()).pack(anchor="w", padx=18, pady=(14,4))
        self._hist_body = ctk.CTkFrame(self._hist_card, fg_color="transparent")
        self._hist_body.pack(fill="x", padx=18, pady=(0,14))
        self._refresh_history()

    def _refresh_history(self):
        for w in self._hist_body.winfo_children(): w.destroy()
        history = ExpensePayment.get_history(self.expense_id)
        if not history:
            ctk.CTkLabel(self._hist_body, text="Aucun paiement enregistré.",
                          font=font_body(), text_color=("#64748B","#94A3B8")).pack(anchor="w")
            return
        style = ttk.Style(); style.theme_use("clam")
        style.configure("ExpD.Treeview", background="#FFFFFF", foreground="#1E293B",
                         rowheight=30, fieldbackground="#FFFFFF", borderwidth=0, font=("Segoe UI",10))
        style.configure("ExpD.Treeview.Heading", background="#7C3AED", foreground="white",
                         font=("Segoe UI",10,"bold"), relief="flat")
        cols    = ["month","amount_paid","payment_date","receipt_number","notes"]
        headers = [("Mois",100),("Montant",100),("Date",95),("N° Reçu",140),("Notes",180)]
        tree    = ttk.Treeview(self._hist_body, columns=cols, show="headings",
                                style="ExpD.Treeview", height=min(max(len(history),1),6))
        for col,(lbl,w) in zip(cols,headers):
            tree.heading(col, text=lbl); tree.column(col, width=w, anchor="center")
        for p in history:
            tree.insert("","end",values=(
                p["month"], f"{p['amount_paid']:.0f} DH",
                p["payment_date"], p["receipt_number"], p.get("notes","")
            ))
        vsb = ttk.Scrollbar(self._hist_body, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=vsb.set)
        tree.pack(side="left", fill="both", expand=True); vsb.pack(side="right", fill="y")

    # ── Save ──────────────────────────────────────────────────────────
    def _save_payment(self):
        month      = self.month_menu.get()
        date_value = self.date_entry.get().strip()
        notes      = self.notes_entry.get().strip()
        try:    amount = float(self.amount_var.get())
        except ValueError:
            ToastNotification(self, "Montant invalide.", success=False); return
        if amount <= 0:
            ToastNotification(self, "Le montant doit être > 0.", success=False); return
        if not date_value:
            ToastNotification(self, "La date est obligatoire.", success=False); return

        # Check if month already paid
        months_data = Expense.get_months(self.expense_id)
        m_info      = months_data.get(month, {})
        if m_info.get("status") == "Paid":
            ToastNotification(self, f"{month} est déjà payé.", success=False); return
        if m_info.get("id") is None:
            ToastNotification(self, "Mois invalide.", success=False); return

        spinner = LoadingSpinner(self, "Enregistrement…")
        self.update_idletasks()
        try:
            payment = ExpensePayment.pay(
                self.expense_id, m_info["id"], month, amount, date_value, notes
            )
            # PDF receipt
            from utils.expense_receipt_generator import generate_expense_receipt_pdf
            path = generate_expense_receipt_pdf(self.expense, payment)
            # Auto-print
            from utils.printer import print_pdf
            printed = print_pdf(path)

            spinner.close()
            # Refresh in-place
            self._refresh_chips()
            self._refresh_history()
            self.notes_entry.delete(0, "end")
            # Update amount for next suggested month
            nm, _, na = Expense.get_next_unpaid_month(self.expense_id)
            if nm:
                self.month_menu.set(nm)
                self.amount_var.set(f"{na:.0f}")

            msg = f"Paiement enregistré ! Reçu {payment['receipt_number']}"
            msg += " – imprimé." if printed else f" – PDF: {os.path.basename(path)}."
            ToastNotification(self, msg, success=True)
            if self.on_change: self.on_change()
        except Exception as ex:
            spinner.close()
            ToastNotification(self, f"Erreur: {ex}", success=False)
