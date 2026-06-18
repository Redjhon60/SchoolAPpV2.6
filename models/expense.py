"""
Expense Model  –  student-payment-mirror architecture
======================================================

Data model
----------
expenses        : one row per expense definition
                  (expense_name, expense_type, annee_scolaire, monthly_amount)

expense_months  : one row per (expense × month)
                  status = 'Paid' | 'Unpaid'
                  amount may differ per month for Variable expenses

expense_payments: immutable payment history (receipt per row)

School months
-------------
Septembre, Octobre, Novembre, Décembre,
Janvier, Février, Mars, Avril, Mai, Juin,
Juillet, Août          ← 12 months total
"""

from datetime import datetime
from database.db_manager import DatabaseManager

# 12 months in school-year order
EXPENSE_MONTHS = [
    "Septembre", "Octobre",  "Novembre",  "Décembre",
    "Janvier",   "Février",  "Mars",      "Avril",
    "Mai",       "Juin",     "Juillet",   "Août",
]

FIXED_TYPES    = ["Loyer", "Internet", "Eau", "Électricité",
                  "Assurance", "Téléphone", "Sécurité", "Abonnement", "Autre Fixe"]
VARIABLE_TYPES = ["Fournitures", "Maintenance", "Réparation", "Événement",
                  "Marketing", "Achat matériel", "Transport", "Divers"]


# ─────────────────────────────────────────────────────────────────────
class Expense:
    """
    CRUD for expense definitions and their per-month payment tracking.
    """

    # ── creation ────────────────────────────────────────────────────
    @staticmethod
    def create(name: str, expense_type: str, annee_scolaire: str,
               monthly_amount: float, notes: str = "",
               per_month_amounts: dict = None) -> int:
        """
        Create an expense definition and generate 12 expense_months rows.

        per_month_amounts : {month_name: amount} – for Variable expenses
                            where each month can differ.
                            If None, monthly_amount is used for all months.
        Returns the new expense id.
        """
        db  = DatabaseManager()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        cur = db.execute(
            "INSERT INTO expenses (expense_name, expense_type, annee_scolaire, "
            "monthly_amount, notes, created_at, updated_at) VALUES (?,?,?,?,?,?,?)",
            (name, expense_type, annee_scolaire, monthly_amount, notes, now, now),
        )
        expense_id = cur.lastrowid

        # Generate one expense_months row per month
        for month in EXPENSE_MONTHS:
            amt = (per_month_amounts or {}).get(month, monthly_amount)
            db.execute(
                "INSERT INTO expense_months (expense_id, month, amount, status) "
                "VALUES (?,?,?,'Unpaid')",
                (expense_id, month, amt),
            )
        return expense_id

    @staticmethod
    def update_definition(expense_id: int, name: str = None,
                          expense_type: str = None, monthly_amount: float = None,
                          notes: str = None):
        db  = DatabaseManager()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        fields, values = [], []
        if name           is not None: fields.append("expense_name=?");    values.append(name)
        if expense_type   is not None: fields.append("expense_type=?");    values.append(expense_type)
        if monthly_amount is not None: fields.append("monthly_amount=?");  values.append(monthly_amount)
        if notes          is not None: fields.append("notes=?");           values.append(notes)
        if not fields: return
        fields.append("updated_at=?"); values.append(now)
        values.append(expense_id)
        db.execute(f"UPDATE expenses SET {','.join(fields)} WHERE id=?", values)

    @staticmethod
    def delete(expense_id: int):
        DatabaseManager().execute("DELETE FROM expenses WHERE id=?", (expense_id,))

    # ── queries ─────────────────────────────────────────────────────
    @staticmethod
    def get_by_id(expense_id: int) -> dict:
        return DatabaseManager().fetchone(
            "SELECT * FROM expenses WHERE id=?", (expense_id,)
        )

    @staticmethod
    def get_all(annee_scolaire: str = None, expense_type: str = None,
                search: str = None) -> list:
        db, q, p = DatabaseManager(), "SELECT * FROM expenses WHERE 1=1", []
        if annee_scolaire:
            q += " AND annee_scolaire=?"; p.append(annee_scolaire)
        if expense_type and expense_type != "Tous":
            q += " AND expense_type=?"; p.append(expense_type)
        if search:
            q += " AND (expense_name LIKE ? OR expense_type LIKE ? OR notes LIKE ?)"
            like = f"%{search}%"; p += [like, like, like]
        q += " ORDER BY expense_name ASC"
        return db.fetchall(q, p)

    # ── per-month helpers ────────────────────────────────────────────
    @staticmethod
    def get_months(expense_id: int) -> dict:
        """Return {month_name: {id, amount, status}} for all 12 months."""
        rows = DatabaseManager().fetchall(
            "SELECT * FROM expense_months WHERE expense_id=?", (expense_id,)
        )
        result = {}
        for r in rows:
            result[r["month"]] = {"id": r["id"], "amount": r["amount"], "status": r["status"]}
        # Ensure all 12 present
        for m in EXPENSE_MONTHS:
            result.setdefault(m, {"id": None, "amount": 0, "status": "Unpaid"})
        return result

    @staticmethod
    def get_next_unpaid_month(expense_id: int):
        """
        Return (month_name, expense_month_id, amount) for the first
        Unpaid month in school-year order, or (None, None, 0).
        """
        months = Expense.get_months(expense_id)
        for month in EXPENSE_MONTHS:
            m = months.get(month, {})
            if m.get("status") == "Unpaid" and m.get("id") is not None:
                return month, m["id"], m.get("amount", 0)
        return None, None, 0

    @staticmethod
    def set_month_amount(expense_id: int, month: str, amount: float):
        """For Variable expenses – update the amount for a specific month."""
        DatabaseManager().execute(
            "UPDATE expense_months SET amount=? WHERE expense_id=? AND month=?",
            (amount, expense_id, month),
        )

    @staticmethod
    def mark_month_paid(expense_month_id: int):
        DatabaseManager().execute(
            "UPDATE expense_months SET status='Paid' WHERE id=?",
            (expense_month_id,),
        )

    # ── payment counting ─────────────────────────────────────────────
    @staticmethod
    def paid_count(expense_id: int) -> int:
        row = DatabaseManager().fetchone(
            "SELECT COUNT(*) as c FROM expense_months "
            "WHERE expense_id=? AND status='Paid'", (expense_id,)
        )
        return row["c"] if row else 0

    @staticmethod
    def total_months_count(expense_id: int) -> int:
        row = DatabaseManager().fetchone(
            "SELECT COUNT(*) as c FROM expense_months WHERE expense_id=?", (expense_id,)
        )
        return row["c"] if row else 0

    # ── KPI aggregations ─────────────────────────────────────────────
    @staticmethod
    def total_paid_amount(annee_scolaire: str = None) -> float:
        """Sum of amounts for Paid months across all expenses."""
        db, q, p = DatabaseManager(), (
            "SELECT COALESCE(SUM(em.amount),0) as t "
            "FROM expense_months em JOIN expenses e ON em.expense_id=e.id "
            "WHERE em.status='Paid'"
        ), []
        if annee_scolaire:
            q += " AND e.annee_scolaire=?"; p.append(annee_scolaire)
        row = db.fetchone(q, p)
        return float(row["t"]) if row else 0.0

    @staticmethod
    def total_expected_amount(annee_scolaire: str = None) -> float:
        """Sum of ALL month amounts (paid + unpaid)."""
        db, q, p = DatabaseManager(), (
            "SELECT COALESCE(SUM(em.amount),0) as t "
            "FROM expense_months em JOIN expenses e ON em.expense_id=e.id WHERE 1=1"
        ), []
        if annee_scolaire:
            q += " AND e.annee_scolaire=?"; p.append(annee_scolaire)
        row = db.fetchone(q, p)
        return float(row["t"]) if row else 0.0

    @staticmethod
    def monthly_paid_amount(annee_scolaire: str, month: str) -> float:
        """Sum paid for a specific school month."""
        db  = DatabaseManager()
        row = db.fetchone(
            "SELECT COALESCE(SUM(em.amount),0) as t "
            "FROM expense_months em JOIN expenses e ON em.expense_id=e.id "
            "WHERE em.status='Paid' AND em.month=? AND e.annee_scolaire=?",
            (month, annee_scolaire),
        )
        return float(row["t"]) if row else 0.0

    @staticmethod
    def count_unpaid_months(annee_scolaire: str = None) -> int:
        db, q, p = DatabaseManager(), (
            "SELECT COUNT(*) as c FROM expense_months em "
            "JOIN expenses e ON em.expense_id=e.id WHERE em.status='Unpaid'"
        ), []
        if annee_scolaire:
            q += " AND e.annee_scolaire=?"; p.append(annee_scolaire)
        row = db.fetchone(q, p)
        return row["c"] if row else 0

    @staticmethod
    def by_type_amounts(annee_scolaire: str = None) -> dict:
        """Return {'Fixe': paid_total, 'Variable': paid_total}.
        Anything in VARIABLE_TYPES is Variable; everything else is Fixe."""
        db, q, p = DatabaseManager(), (
            "SELECT e.expense_type, COALESCE(SUM(em.amount),0) as t "
            "FROM expense_months em JOIN expenses e ON em.expense_id=e.id "
            "WHERE em.status='Paid'"
        ), []
        if annee_scolaire:
            q += " AND e.annee_scolaire=?"; p.append(annee_scolaire)
        q += " GROUP BY e.expense_type"
        rows   = db.fetchall(q, p)
        result = {"Fixe": 0.0, "Variable": 0.0}
        for r in rows:
            etype = r["expense_type"]
            bucket = "Variable" if (etype in VARIABLE_TYPES or etype == "Variable") else "Fixe"
            result[bucket] += float(r["t"])
        return result

    @staticmethod
    def monthly_evolution(annee_scolaire: str) -> list:
        """[{month, paid, unpaid, total}] for all 12 months."""
        db = DatabaseManager()
        results = []
        for month in EXPENSE_MONTHS:
            paid_row = db.fetchone(
                "SELECT COALESCE(SUM(em.amount),0) as t FROM expense_months em "
                "JOIN expenses e ON em.expense_id=e.id "
                "WHERE em.month=? AND e.annee_scolaire=? AND em.status='Paid'",
                (month, annee_scolaire),
            )
            all_row = db.fetchone(
                "SELECT COALESCE(SUM(em.amount),0) as t FROM expense_months em "
                "JOIN expenses e ON em.expense_id=e.id "
                "WHERE em.month=? AND e.annee_scolaire=?",
                (month, annee_scolaire),
            )
            paid  = float(paid_row["t"]) if paid_row  else 0.0
            total = float(all_row["t"])  if all_row   else 0.0
            results.append({"month": month, "paid": paid,
                            "unpaid": total - paid, "total": total})
        return results


# ─────────────────────────────────────────────────────────────────────
class ExpensePayment:
    """Immutable payment history (one record per paid month)."""

    @staticmethod
    def generate_receipt_number() -> str:
        db   = DatabaseManager()
        last = int(db.get_setting("last_expense_receipt_seq", "0") or "0")
        nxt  = last + 1
        db.set_setting("last_expense_receipt_seq", str(nxt))
        return f"EXP-{datetime.now().year}-{nxt:06d}"

    @staticmethod
    def pay(expense_id: int, expense_month_id: int, month: str,
            amount_paid: float, payment_date: str, notes: str = "") -> dict:
        """
        Atomic payment: mark month as Paid + create history record.
        Returns the payment row dict (includes receipt_number).
        """
        db  = DatabaseManager()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        rcpt = ExpensePayment.generate_receipt_number()

        cur = db.execute(
            "INSERT INTO expense_payments "
            "(expense_id, expense_month_id, month, amount_paid, "
            " payment_date, receipt_number, notes, created_at) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (expense_id, expense_month_id, month,
             amount_paid, payment_date, rcpt, notes, now),
        )
        Expense.mark_month_paid(expense_month_id)
        return db.fetchone("SELECT * FROM expense_payments WHERE id=?", (cur.lastrowid,))

    @staticmethod
    def get_history(expense_id: int = None) -> list:
        db, q, p = DatabaseManager(), (
            "SELECT ep.*, e.expense_name, e.expense_type, e.annee_scolaire "
            "FROM expense_payments ep JOIN expenses e ON ep.expense_id=e.id WHERE 1=1"
        ), []
        if expense_id:
            q += " AND ep.expense_id=?"; p.append(expense_id)
        q += " ORDER BY ep.payment_date DESC, ep.id DESC"
        return db.fetchall(q, p)
