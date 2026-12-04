"""Predefined and custom categories (SC2) and the "Tailor" questionnaire."""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

import db
from models.category import COLOURS, ICONS, SPENDING_TYPES, Category
from repositories import CategoryRepository
from routes.helpers import login_required, parse_money_field

bp = Blueprint("categories", __name__, url_prefix="/categories")


@bp.route("/")
@login_required
def index():
    repo = CategoryRepository(db.get_db())
    categories = repo.list_for_user(g.user.id)
    counts = {c.id: repo.transaction_count(g.user.id, c.id) for c in categories}
    return render_template("categories/list.html", categories=categories, counts=counts,
                           spending_types=SPENDING_TYPES)


def _form(existing: Category | None):
    """Shared add/edit handler."""
    repo = CategoryRepository(db.get_db())
    form, errors = request.form, {}
    kind = existing.kind if existing else request.args.get("kind", "expense")
    if request.method == "POST":
        kind = existing.kind if existing else form.get("kind", "expense")
        floor = parse_money_field(form, "floor", errors, required=False)
        parent_id = None
        if kind == "income" and not existing:
            # Custom income always sits under "Other income" (client's choice):
            # e.g. Other income > Tutoring.
            parent = repo.other_income_parent(g.user.id)
            parent_id = parent.id if parent else None
        elif existing:
            parent_id = existing.parent_id

        category = Category(g.user.id, form.get("name", ""), kind, form.get("colour", ""),
                            form.get("icon", ""), form.get("spending_type", "flexible"),
                            floor, parent_id, existing.is_default if existing else False,
                            existing.id if existing else None)
        for field, message in category.validate().items():
            errors.setdefault(field, message)
        if "name" not in errors and repo.name_exists(g.user.id, category.name,
                                                     existing.id if existing else None):
            errors["name"] = f"You already have a category called “{category.name}”."
        if not errors:
            if existing:
                repo.update(category)
                flash(f"Saved “{category.name}”.", "success")
            else:
                repo.add(category)
                flash(f"Added “{category.name}”.", "success")
            return redirect(url_for("categories.index"))
    return render_template("categories/form.html", category=existing, form=form,
                           errors=errors, kind=kind, colours=COLOURS, icon_choices=ICONS,
                           spending_types=SPENDING_TYPES)


@bp.route("/new", methods=["GET", "POST"])
@login_required
def new():
    return _form(None)


@bp.route("/<int:category_id>/edit", methods=["GET", "POST"])
@login_required
def edit(category_id: int):
    category = CategoryRepository(db.get_db()).get(g.user.id, category_id)
    if category is None:
        abort(404)
    return _form(category)


@bp.route("/<int:category_id>/delete", methods=["GET", "POST"])
@login_required
def delete(category_id: int):
    """Delete a category. If transactions use it, ask where to move them (SC2)."""
    repo = CategoryRepository(db.get_db())
    category = repo.get(g.user.id, category_id)
    if category is None:
        abort(404)
    used = repo.transaction_count(g.user.id, category_id)
    children = repo.child_count(g.user.id, category_id)
    # Possible destinations: same kind, not itself.
    targets = [c for c in repo.list_for_user(g.user.id, category.kind) if c.id != category_id]
    error = None

    if request.method == "POST" and not children:
        target_id = None
        if used:
            try:
                target_id = int(request.form.get("move_to", ""))
            except ValueError:
                target_id = None
            if target_id not in {c.id for c in targets}:
                error = "Choose where to move the transactions."
        if error is None:
            moved = repo.reassign_and_delete(g.user.id, category_id, target_id)
            note = f" {moved} transaction(s) moved." if moved else ""
            flash(f"Deleted “{category.name}”.{note}", "success")
            return redirect(url_for("categories.index"))

    return render_template("categories/delete.html", category=category, used=used,
                           children=children, targets=targets, error=error)


@bp.route("/tailor", methods=["GET", "POST"])
@login_required
def tailor():
    """Questionnaire: for each expense, is it fixed, essential or flexible,
    and what is the least you could spend on it? Plus other income sources.
    The answers personalise the savings suggestions built in Milestone 5."""
    repo = CategoryRepository(db.get_db())
    expenses = repo.list_for_user(g.user.id, "expense")
    errors = {}
    if request.method == "POST":
        answers = []
        for c in expenses:
            spending_type = request.form.get(f"type_{c.id}", c.spending_type)
            if spending_type not in SPENDING_TYPES:
                errors[f"type_{c.id}"] = "Choose one option."
            # Fixed: the usual monthly amount. Others: the least you could manage.
            floor = parse_money_field(request.form, f"floor_{c.id}", errors, required=False)
            answers.append((c.id, spending_type, floor))
        if not errors:
            for category_id, spending_type, floor in answers:
                repo.update_spending_profile(g.user.id, category_id, spending_type, floor)
            flash("Thanks! Your categories are tailored to you.", "success")
            if request.args.get("first"):
                return redirect(url_for("budgets.edit", first=1))
            return redirect(url_for("categories.index"))
    incomes = repo.list_for_user(g.user.id, "income")
    return render_template("categories/tailor.html", expenses=expenses, incomes=incomes,
                           errors=errors, form=request.form, first=request.args.get("first"),
                           spending_types=SPENDING_TYPES)
