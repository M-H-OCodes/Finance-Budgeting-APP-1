"""Export and backup (E4): CSV, printable monthly report, JSON backup/restore."""
from flask import Blueprint, Response, flash, g, redirect, render_template, request, url_for

import db
from repositories import (BackupRepository, BudgetRepository, CategoryRepository, GoalRepository,
                          RecurringRuleRepository, TransactionRepository)
from routes.helpers import login_required, month_from_request, today
from services.budget_calculator import BudgetCalculator
from services.report_exporter import BackupError, ReportExporter
from services.spending_analysis import SpendingAnalyzer

bp = Blueprint("reports", __name__, url_prefix="/reports")
MAX_UPLOAD = 5 * 1024 * 1024        # 5 MB is far more than years of data


@bp.route("/")
@login_required
def index():
    return render_template("reports/index.html", month=month_from_request())


@bp.route("/transactions.csv")
@login_required
def csv_export():
    txns = TransactionRepository(db.get_db()).all_for_user(g.user.id)
    filename = f"kifaro-transactions-{today():%Y-%m-%d}.csv"
    # utf-8-sig adds a marker so Excel shows "›" and Urdu text correctly.
    return Response(ReportExporter.to_csv(txns).encode("utf-8-sig"), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={filename}"})


@bp.route("/backup.json")
@login_required
def backup():
    conn = db.get_db()
    text = ReportExporter.build_backup(
        g.user, CategoryRepository(conn).list_for_user(g.user.id),
        TransactionRepository(conn).all_for_user(g.user.id),
        BudgetRepository(conn).list_for_user(g.user.id),
        GoalRepository(conn).list_for_user(g.user.id),
        RecurringRuleRepository(conn).list_for_user(g.user.id))
    return Response(text, mimetype="application/json", headers={
        "Content-Disposition": f"attachment; filename=kifaro-backup-{today():%Y-%m-%d}.json"})


@bp.route("/restore", methods=["POST"])
@login_required
def restore():
    """Validate the uploaded backup completely, THEN replace the data."""
    upload = request.files.get("backup")
    if not request.form.get("confirm"):
        flash("Tick the box to confirm that restoring replaces your current data.", "warning")
        return redirect(url_for("reports.index"))
    if upload is None or not upload.filename:
        flash("Choose a backup file first.", "warning")
        return redirect(url_for("reports.index"))
    raw = upload.read(MAX_UPLOAD + 1)
    if len(raw) > MAX_UPLOAD:
        flash("That file is too big to be a Kifaro backup (max 5 MB).", "danger")
        return redirect(url_for("reports.index"))
    try:
        data = ReportExporter().parse_backup(raw.decode("utf-8-sig"), g.user.id, today())
    except (BackupError, UnicodeDecodeError) as e:
        problems = e.errors if isinstance(e, BackupError) else ["The file is not text."]
        return render_template("reports/index.html", month=month_from_request(),
                               restore_errors=problems[:15], more=max(len(problems) - 15, 0))
    counts = BackupRepository(db.get_db()).replace_all(g.user.id, data)
    flash(f"Backup restored: {counts['transactions']} transactions, "
          f"{counts['categories']} categories, {counts['budgets']} budgets.", "success")
    return redirect(url_for("dashboard.index"))


@bp.route("/monthly")
@login_required
def monthly():
    """A clean page for printing / Save as PDF."""
    conn = db.get_db()
    month = month_from_request()
    txns = TransactionRepository(conn)
    categories = CategoryRepository(conn).list_for_user(g.user.id)
    spend = txns.spend_by_category(g.user.id, month)
    budget = BudgetRepository(conn).get_for_month(g.user.id, month)
    calculator = BudgetCalculator()
    totals = txns.totals_for_month(g.user.id, month)
    return render_template("reports/monthly.html", month=month, totals=totals, budget=budget,
                           lines=calculator.lines(budget, categories, spend) if budget else [],
                           overall=calculator.overall(budget, totals["expense"]) if budget else None,
                           slices=SpendingAnalyzer().breakdown(categories, spend),
                           transactions=txns.list_for_month(g.user.id, month), generated=today())
