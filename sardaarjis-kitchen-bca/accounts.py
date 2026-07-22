"""
accounts.py — Customer accounts blueprint.

Session-based auth for customers, separate from the admin session
(uses "user_id" in session; admin uses "is_admin"). Registered
customers get their name/phone/address pre-filled at checkout and can
view their past orders on /account.

Guest checkout still works — logging in is optional.
"""
from functools import wraps
from flask import (
    Blueprint, render_template, request, redirect, url_for, session, flash, g
)
from werkzeug.security import generate_password_hash, check_password_hash

import database

accounts_bp = Blueprint("accounts", __name__)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to view your account.", "error")
            return redirect(url_for("accounts.login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def load_logged_in_user():
    """Called from app.py's before_request. Populates g.user for templates."""
    user_id = session.get("user_id")
    if user_id is None:
        g.user = None
    else:
        db = database.get_db()
        g.user = db.execute("SELECT * FROM customers WHERE id = ?", (user_id,)).fetchone()


@accounts_bp.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("accounts.account"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        address = request.form.get("address", "").strip()

        error = None
        if not name or not phone or not email or not password:
            error = "Please fill in all required fields."
        elif len(password) < 6:
            error = "Password must be at least 6 characters."

        db = database.get_db()
        if error is None:
            existing = db.execute(
                "SELECT id FROM customers WHERE email = ?", (email,)
            ).fetchone()
            if existing is not None:
                error = "An account with that email already exists."

        if error:
            flash(error, "error")
            return render_template("register.html")

        cur = db.execute(
            "INSERT INTO customers (name, phone, email, password_hash, address) "
            "VALUES (?, ?, ?, ?, ?)",
            (name, phone, email, generate_password_hash(password), address),
        )
        db.commit()
        session.clear()
        session["user_id"] = cur.lastrowid
        flash(f"Welcome, {name}! Your account has been created.", "success")
        return redirect(url_for("home"))

    return render_template("register.html")


@accounts_bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("accounts.account"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        db = database.get_db()
        user = db.execute("SELECT * FROM customers WHERE email = ?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            flash(f"Welcome back, {user['name']}!", "success")
            next_url = request.args.get("next") or url_for("home")
            return redirect(next_url)
        flash("Invalid email or password.", "error")

    return render_template("login.html")


@accounts_bp.route("/logout")
def logout():
    session.pop("user_id", None)
    flash("Logged out.", "success")
    return redirect(url_for("home"))


@accounts_bp.route("/account")
@login_required
def account():
    db = database.get_db()
    orders = db.execute(
        "SELECT * FROM orders WHERE user_id = ? ORDER BY id DESC", (g.user["id"],)
    ).fetchall()
    return render_template("account.html", orders=orders)


@accounts_bp.route("/account/orders/<int:order_id>")
@login_required
def order_track(order_id):
    db = database.get_db()
    order = db.execute(
        "SELECT * FROM orders WHERE id = ? AND user_id = ?", (order_id, g.user["id"])
    ).fetchone()
    if order is None:
        flash("Order not found.", "error")
        return redirect(url_for("accounts.account"))

    items = db.execute(
        "SELECT oi.*, "
        "(SELECT id FROM reviews WHERE order_id = oi.order_id AND menu_item_id = oi.menu_item_id) AS review_id, "
        "(SELECT rating FROM reviews WHERE order_id = oi.order_id AND menu_item_id = oi.menu_item_id) AS my_rating, "
        "(SELECT comment FROM reviews WHERE order_id = oi.order_id AND menu_item_id = oi.menu_item_id) AS my_comment "
        "FROM order_items oi WHERE oi.order_id = ?",
        (order_id,),
    ).fetchall()
    return render_template("order_track.html", order=order, items=items)


@accounts_bp.route("/account/orders/<int:order_id>/review/<int:menu_item_id>", methods=["POST"])
@login_required
def review_submit(order_id, menu_item_id):
    db = database.get_db()
    order = db.execute(
        "SELECT * FROM orders WHERE id = ? AND user_id = ?", (order_id, g.user["id"])
    ).fetchone()
    if order is None:
        flash("Order not found.", "error")
        return redirect(url_for("accounts.account"))
    if order["status"] != "Delivered":
        flash("You can rate an order once it has been delivered.", "error")
        return redirect(url_for("accounts.order_track", order_id=order_id))

    order_item = db.execute(
        "SELECT * FROM order_items WHERE order_id = ? AND menu_item_id = ?",
        (order_id, menu_item_id),
    ).fetchone()
    if order_item is None:
        flash("That item isn't part of this order.", "error")
        return redirect(url_for("accounts.order_track", order_id=order_id))

    rating = request.form.get("rating", type=int)
    comment = request.form.get("comment", "").strip() or None
    if not rating or rating < 1 or rating > 5:
        flash("Please choose a rating between 1 and 5 stars.", "error")
        return redirect(url_for("accounts.order_track", order_id=order_id))

    existing = db.execute(
        "SELECT id FROM reviews WHERE order_id = ? AND menu_item_id = ?",
        (order_id, menu_item_id),
    ).fetchone()
    if existing is not None:
        db.execute(
            "UPDATE reviews SET rating = ?, comment = ? WHERE id = ?",
            (rating, comment, existing["id"]),
        )
    else:
        db.execute(
            "INSERT INTO reviews (order_id, menu_item_id, user_id, customer_name, item_name, rating, comment) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (order_id, menu_item_id, g.user["id"], g.user["name"], order_item["item_name"], rating, comment),
        )
    db.commit()
    flash("Thanks for your review!", "success")
    return redirect(url_for("accounts.order_track", order_id=order_id))
