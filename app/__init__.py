"""splitfair web: shared expenses for groups."""

import csv
import io
import os
import secrets
import sqlite3

from flask import (Flask, Response, abort, flash, jsonify, redirect,
                   render_template, request, session, url_for)

from . import db
from .money import format_cents, parse_amount, settle


def create_app(config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
        DATABASE=os.path.join(app.instance_path, "splitfair.db"),
        MAX_CONTENT_LENGTH=64 * 1024,
    )
    app.config.update(config or {})
    os.makedirs(app.instance_path, exist_ok=True)
    app.teardown_appcontext(db.close_db)
    app.add_template_filter(format_cents, "money")
    with app.app_context():
        db.init_db()

    @app.before_request
    def check_csrf():
        """Reject form posts that did not come from our own pages."""
        if request.method == "POST":
            sent = request.form.get("csrf_token", "")
            expected = session.get("csrf_token", "")
            if not expected or not secrets.compare_digest(
                    sent.encode(), expected.encode()):
                abort(400, "Your form expired. Reload the page and try again.")

    @app.context_processor
    def csrf_token():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_hex(16)
        return {"csrf_token": session["csrf_token"]}

    def get_group(group_id):
        row = db.get_db().execute(
            "SELECT id, name FROM groups WHERE id = ?", (group_id,)).fetchone()
        if row is None:
            abort(404)
        return row

    def clean_name(field, limit=60):
        value = " ".join(request.form.get(field, "").split())
        if not value or len(value) > limit:
            raise ValueError(f"Enter 1 to {limit} characters.")
        return value

    def back(group_id):
        return redirect(url_for("show_group", group_id=group_id))

    def summary(group_id):
        names = {m["id"]: m["name"] for m in db.members(group_id)}
        totals = db.balances(group_id)
        return names, totals, settle(totals)

    @app.get("/")
    def index():
        groups = db.get_db().execute(
            "SELECT id, name FROM groups ORDER BY id DESC").fetchall()
        return render_template("index.html", groups=groups)

    @app.post("/groups")
    def create_group():
        try:
            name = clean_name("name")
        except ValueError as error:
            flash(str(error))
            return redirect(url_for("index"))
        conn = db.get_db()
        with conn:
            group_id = conn.execute(
                "INSERT INTO groups (name) VALUES (?)", (name,)).lastrowid
        return back(group_id)

    @app.get("/groups/<int:group_id>")
    def show_group(group_id):
        group = get_group(group_id)
        names, totals, payments = summary(group_id)
        return render_template(
            "group.html", group=group, members=db.members(group_id),
            expenses=db.expenses(group_id), names=names, totals=totals,
            payments=payments)

    @app.post("/groups/<int:group_id>/members")
    def add_member(group_id):
        get_group(group_id)
        conn = db.get_db()
        try:
            name = clean_name("name", 30)
            with conn:
                conn.execute(
                    "INSERT INTO members (group_id, name) VALUES (?, ?)",
                    (group_id, name))
        except ValueError as error:
            flash(str(error))
        except sqlite3.IntegrityError:
            flash("That person is already in the group.")
        return back(group_id)

    @app.post("/groups/<int:group_id>/expenses")
    def new_expense(group_id):
        get_group(group_id)
        valid = {m["id"] for m in db.members(group_id)}
        try:
            description = clean_name("description")
            cents = parse_amount(request.form.get("amount", ""))
            payer = request.form.get("payer", type=int)
            people = sorted(set(request.form.getlist("participants", type=int)))
            if payer not in valid or not people or not set(people) <= valid:
                raise ValueError("Choose who paid and who shares the cost.")
        except ValueError as error:
            flash(str(error))
        else:
            db.add_expense(group_id, payer, description, cents, people)
        return back(group_id)

    @app.post("/groups/<int:group_id>/payments")
    def record_payment(group_id):
        """Mark a suggested payment as done."""
        get_group(group_id)
        wanted = (request.form.get("debtor", type=int),
                  request.form.get("creditor", type=int),
                  request.form.get("cents", type=int))
        # Only accept a payment that is still suggested (stops double clicks).
        if wanted in summary(group_id)[2]:
            debtor, creditor, cents = wanted
            db.add_expense(group_id, debtor, "Payment", cents, [creditor])
        else:
            flash("The balances have changed. Check the new suggestions.")
        return back(group_id)

    @app.post("/groups/<int:group_id>/expenses/<int:expense_id>/delete")
    def delete_expense(group_id, expense_id):
        conn = db.get_db()
        with conn:
            conn.execute("DELETE FROM expenses WHERE id = ? AND group_id = ?",
                         (expense_id, group_id))
        return back(group_id)

    @app.get("/groups/<int:group_id>/export.csv")
    def export_csv(group_id):
        get_group(group_id)

        def safe(text):
            """Stop spreadsheet programs running text as a formula."""
            return "'" + text if text.startswith(("=", "+", "-", "@")) else text

        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["description", "payer", "amount", "participants"])
        for e in reversed(db.expenses(group_id)):
            writer.writerow([safe(e["description"]), safe(e["payer"]),
                             format_cents(e["cents"]), safe(e["participants"])])
        return Response(
            buffer.getvalue(), mimetype="text/csv",
            headers={"Content-Disposition":
                     f"attachment; filename=group-{group_id}.csv"})

    @app.get("/api/groups/<int:group_id>")
    def api_group(group_id):
        group = get_group(group_id)
        names, totals, payments = summary(group_id)
        return jsonify(
            name=group["name"],
            balances={names[i]: format_cents(c) for i, c in totals.items()},
            payments=[{"from": names[d], "to": names[c],
                       "amount": format_cents(a)} for d, c, a in payments])

    return app
