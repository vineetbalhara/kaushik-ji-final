"""
admin.py — Admin panel blueprint.

Session-based authentication (no third-party auth library, so it's easy
to explain line-by-line). Every route except /admin/login is protected
by the @admin_required decorator.
"""
import os
import uuid
from functools import wraps
from flask import (
    Blueprint, render_template, request, redirect, url_for, session, flash,
    current_app
)
from werkzeug.security import check_password_hash
from werkzeug.utils import secure_filename

import database
import sms
import mailer

admin_bp = Blueprint("admin", __name__, url_prefix="/admin", template_folder="templates/admin")

# Kept in sync with RESTAURANT["name"] in app.py — used for SMS message text.
RESTAURANT_NAME = "Kaushik Ji's Kitchen"

ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
UPLOAD_SUBDIR = "uploads"  # lives under static/


def _allowed_image(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_IMAGE_EXTENSIONS


def _save_uploaded_image(file_storage):
    """Save an uploaded dish photo to static/uploads and return its URL path,
    or None if no valid file was provided."""
    if not file_storage or not file_storage.filename:
        return None
    if not _allowed_image(file_storage.filename):
        flash("Photo must be a PNG, JPG, GIF, or WEBP file.", "error")
        return None

    ext = file_storage.filename.rsplit(".", 1)[1].lower()
    filename = secure_filename(f"{uuid.uuid4().hex}.{ext}")

    upload_dir = os.path.join(current_app.static_folder, UPLOAD_SUBDIR)
    os.makedirs(upload_dir, exist_ok=True)
    file_storage.save(os.path.join(upload_dir, filename))

    return url_for("static", filename=f"{UPLOAD_SUBDIR}/{filename}")


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("is_admin"):
            flash("Please log in to access the admin panel.", "error")
            return redirect(url_for("admin.login"))
        return view(*args, **kwargs)
    return wrapped


@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        db = database.get_db()
        admin = db.execute("SELECT * FROM admins WHERE username = ?", (username,)).fetchone()
        if admin and check_password_hash(admin["password_hash"], password):
            session["is_admin"] = True
            session["admin_username"] = admin["username"]
            flash("Welcome back!", "success")
            return redirect(url_for("admin.dashboard"))
        flash("Invalid username or password.", "error")
    return render_template("admin/login.html")


@admin_bp.route("/logout")
def logout():
    session.pop("is_admin", None)
    session.pop("admin_username", None)
    flash("Logged out.", "success")
    return redirect(url_for("admin.login"))


@admin_bp.route("/")
@admin_required
def dashboard():
    db = database.get_db()
    stats = {
        "menu_items": db.execute("SELECT COUNT(*) c FROM menu_items").fetchone()["c"],
        "orders": db.execute("SELECT COUNT(*) c FROM orders").fetchone()["c"],
        "pending_orders": db.execute(
            "SELECT COUNT(*) c FROM orders WHERE status = 'Pending'"
        ).fetchone()["c"],
        "messages": db.execute("SELECT COUNT(*) c FROM contact_messages").fetchone()["c"],
        "customers": db.execute("SELECT COUNT(*) c FROM customers").fetchone()["c"],
        "revenue": db.execute(
            "SELECT COALESCE(SUM(total_amount), 0) s FROM orders WHERE status != 'Cancelled'"
        ).fetchone()["s"],
    }
    recent_orders = db.execute(
        "SELECT * FROM orders ORDER BY id DESC LIMIT 5"
    ).fetchall()

    # Best-selling items by quantity sold (across all non-cancelled orders).
    best_sellers = db.execute(
        "SELECT oi.item_name AS name, SUM(oi.quantity) AS qty, "
        "SUM(oi.price * oi.quantity) AS revenue "
        "FROM order_items oi "
        "JOIN orders o ON o.id = oi.order_id "
        "WHERE o.status != 'Cancelled' "
        "GROUP BY oi.item_name ORDER BY qty DESC LIMIT 5"
    ).fetchall()
    best_sellers = [dict(r) for r in best_sellers]
    max_qty = max((r["qty"] for r in best_sellers), default=0) or 1
    for r in best_sellers:
        r["pct"] = round(r["qty"] / max_qty * 100)

    # Revenue by menu category.
    category_revenue = db.execute(
        "SELECT c.title AS name, COALESCE(SUM(oi.price * oi.quantity), 0) AS revenue "
        "FROM categories c "
        "LEFT JOIN menu_items mi ON mi.category_id = c.id "
        "LEFT JOIN order_items oi ON oi.menu_item_id = mi.id "
        "LEFT JOIN orders o ON o.id = oi.order_id AND o.status != 'Cancelled' "
        "GROUP BY c.id ORDER BY revenue DESC"
    ).fetchall()
    category_revenue = [dict(r) for r in category_revenue]
    max_cat_revenue = max((r["revenue"] for r in category_revenue), default=0) or 1
    for r in category_revenue:
        r["pct"] = round(r["revenue"] / max_cat_revenue * 100)

    # Orders placed per day over the last 7 days.
    daily = db.execute(
        "SELECT date(created_at) AS day, COUNT(*) AS orders, "
        "COALESCE(SUM(total_amount), 0) AS revenue "
        "FROM orders WHERE date(created_at) >= date('now', '-6 days', 'localtime') "
        "GROUP BY day ORDER BY day"
    ).fetchall()
    daily_by_date = {r["day"]: dict(r) for r in daily}
    last_7_days = []
    for i in range(6, -1, -1):
        day = db.execute("SELECT date('now', ?, 'localtime') AS d", (f"-{i} days",)).fetchone()["d"]
        row = daily_by_date.get(day, {"day": day, "orders": 0, "revenue": 0})
        last_7_days.append(row)
    max_daily_orders = max((r["orders"] for r in last_7_days), default=0) or 1
    for r in last_7_days:
        r["pct"] = round(r["orders"] / max_daily_orders * 100)

    return render_template(
        "admin/dashboard.html",
        stats=stats,
        recent_orders=recent_orders,
        best_sellers=best_sellers,
        category_revenue=category_revenue,
        last_7_days=last_7_days,
    )


# ---------- Menu CRUD ----------

@admin_bp.route("/menu")
@admin_required
def menu_list():
    db = database.get_db()
    items = db.execute(
        "SELECT menu_items.*, categories.title AS category_title "
        "FROM menu_items JOIN categories ON menu_items.category_id = categories.id "
        "ORDER BY categories.title, menu_items.name"
    ).fetchall()
    return render_template("admin/menu_list.html", items=items)


@admin_bp.route("/menu/add", methods=["GET", "POST"])
@admin_required
def menu_add():
    db = database.get_db()
    categories = db.execute("SELECT * FROM categories ORDER BY title").fetchall()
    if request.method == "POST":
        name, description, price, category_id, badge, image_url, ok = _read_menu_form(request)
        uploaded_url = _save_uploaded_image(request.files.get("image_file"))
        if uploaded_url:
            image_url = uploaded_url
        if not ok:
            flash("Please fill in name, description, price, and category correctly.", "error")
        else:
            db.execute(
                "INSERT INTO menu_items (category_id, name, description, price, badge, image_url) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (category_id, name, description, price, badge, image_url),
            )
            db.commit()
            flash(f'"{name}" added to the menu.', "success")
            return redirect(url_for("admin.menu_list"))
    return render_template("admin/menu_form.html", categories=categories, item=None)


@admin_bp.route("/menu/edit/<int:item_id>", methods=["GET", "POST"])
@admin_required
def menu_edit(item_id):
    db = database.get_db()
    item = db.execute("SELECT * FROM menu_items WHERE id = ?", (item_id,)).fetchone()
    if item is None:
        flash("Menu item not found.", "error")
        return redirect(url_for("admin.menu_list"))
    categories = db.execute("SELECT * FROM categories ORDER BY title").fetchall()

    if request.method == "POST":
        name, description, price, category_id, badge, image_url, ok = _read_menu_form(request)
        uploaded_url = _save_uploaded_image(request.files.get("image_file"))
        if uploaded_url:
            image_url = uploaded_url
        is_available = 1 if request.form.get("is_available") == "on" else 0
        if not ok:
            flash("Please fill in name, description, price, and category correctly.", "error")
        else:
            db.execute(
                "UPDATE menu_items SET category_id=?, name=?, description=?, price=?, badge=?, "
                "image_url=?, is_available=? WHERE id=?",
                (category_id, name, description, price, badge, image_url, is_available, item_id),
            )
            db.commit()
            flash(f'"{name}" updated.', "success")
            return redirect(url_for("admin.menu_list"))

    return render_template("admin/menu_form.html", categories=categories, item=item)


@admin_bp.route("/menu/delete/<int:item_id>", methods=["POST"])
@admin_required
def menu_delete(item_id):
    db = database.get_db()
    db.execute("DELETE FROM menu_items WHERE id = ?", (item_id,))
    db.commit()
    flash("Menu item deleted.", "success")
    return redirect(url_for("admin.menu_list"))


def _read_menu_form(request):
    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()
    price_raw = request.form.get("price", "").strip()
    category_id = request.form.get("category_id", type=int)
    badge = request.form.get("badge", "").strip() or None
    image_url = request.form.get("image_url", "").strip() or None

    ok = bool(name) and bool(description) and bool(category_id) and price_raw.isdigit()
    price = int(price_raw) if price_raw.isdigit() else None
    return name, description, price, category_id, badge, image_url, ok


# ---------- Orders ----------

@admin_bp.route("/orders")
@admin_required
def orders_list():
    db = database.get_db()
    orders = db.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
    return render_template("admin/orders.html", orders=orders)


@admin_bp.route("/orders/<int:order_id>")
@admin_required
def order_detail(order_id):
    db = database.get_db()
    order = db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if order is None:
        flash("Order not found.", "error")
        return redirect(url_for("admin.orders_list"))
    items = db.execute(
        "SELECT oi.*, mi.image_url AS image_url FROM order_items oi "
        "LEFT JOIN menu_items mi ON mi.id = oi.menu_item_id "
        "WHERE oi.order_id = ?",
        (order_id,),
    ).fetchall()
    return render_template("admin/order_detail.html", order=order, items=items)


@admin_bp.route("/orders/<int:order_id>/status", methods=["POST"])
@admin_required
def order_update_status(order_id):
    status = request.form.get("status")
    if status in ("Pending", "Preparing", "Out for Delivery", "Delivered", "Cancelled"):
        db = database.get_db()
        db.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order_id))
        db.commit()
        order = db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        if order is not None:
            sms.send_sms(
                order["phone"],
                sms.order_status_message(RESTAURANT_NAME, order_id, status),
            )
            if order["email"]:
                subject, body = mailer.order_status_email(
                    RESTAURANT_NAME, order_id, order["customer_name"], status
                )
                mailer.send_email(order["email"], subject, body)
        flash("Order status updated.", "success")
    return redirect(url_for("admin.order_detail", order_id=order_id))


# ---------- Contact messages ----------

@admin_bp.route("/messages")
@admin_required
def messages_list():
    db = database.get_db()
    messages = db.execute("SELECT * FROM contact_messages ORDER BY id DESC").fetchall()
    return render_template("admin/messages.html", messages=messages)


# ---------- Customers ----------

@admin_bp.route("/customers")
@admin_required
def customers_list():
    db = database.get_db()
    customers = db.execute(
        "SELECT cu.*, "
        "(SELECT COUNT(*) FROM orders o WHERE o.user_id = cu.id) AS order_count, "
        "(SELECT COALESCE(SUM(total_amount), 0) FROM orders o WHERE o.user_id = cu.id "
        " AND o.status != 'Cancelled') AS total_spent "
        "FROM customers cu ORDER BY cu.id DESC"
    ).fetchall()
    return render_template("admin/customers.html", customers=customers)


# ---------- Categories ----------

@admin_bp.route("/categories")
@admin_required
def categories_list():
    db = database.get_db()
    categories = db.execute(
        "SELECT categories.*, "
        "(SELECT COUNT(*) FROM menu_items WHERE menu_items.category_id = categories.id) AS item_count "
        "FROM categories ORDER BY categories.title"
    ).fetchall()
    return render_template("admin/categories_list.html", categories=categories)


def _read_category_form(request):
    slug = request.form.get("slug", "").strip().lower().replace(" ", "-")
    title = request.form.get("title", "").strip()
    subtitle = request.form.get("subtitle", "").strip()
    rating = request.form.get("rating", "").strip()
    prep_time = request.form.get("prep_time", "").strip()
    image_url = request.form.get("image_url", "").strip()
    ok = bool(slug) and bool(title) and bool(subtitle) and bool(rating) and bool(prep_time)
    return slug, title, subtitle, rating, prep_time, image_url, ok


@admin_bp.route("/categories/add", methods=["GET", "POST"])
@admin_required
def category_add():
    if request.method == "POST":
        slug, title, subtitle, rating, prep_time, image_url, ok = _read_category_form(request)
        db = database.get_db()
        slug_taken = False
        if ok:
            existing = db.execute("SELECT id FROM categories WHERE slug = ?", (slug,)).fetchone()
            if existing is not None:
                ok = False
                slug_taken = True
        if not ok:
            if slug_taken:
                flash("A category with that slug already exists.", "error")
            else:
                flash("Please fill in all fields.", "error")
        if ok:
            db.execute(
                "INSERT INTO categories (slug, title, subtitle, rating, prep_time, image_url) VALUES (?, ?, ?, ?, ?, ?)",
                (slug, title, subtitle, rating, prep_time, image_url or None),
            )
            db.commit()
            flash(f'Category "{title}" added.', "success")
            return redirect(url_for("admin.categories_list"))
    return render_template("admin/category_form.html", category=None)


@admin_bp.route("/categories/edit/<int:category_id>", methods=["GET", "POST"])
@admin_required
def category_edit(category_id):
    db = database.get_db()
    category = db.execute("SELECT * FROM categories WHERE id = ?", (category_id,)).fetchone()
    if category is None:
        flash("Category not found.", "error")
        return redirect(url_for("admin.categories_list"))

    if request.method == "POST":
        slug, title, subtitle, rating, prep_time, image_url, ok = _read_category_form(request)
        if ok:
            clash = db.execute(
                "SELECT id FROM categories WHERE slug = ? AND id != ?", (slug, category_id)
            ).fetchone()
            if clash is not None:
                ok = False
                flash("Another category already uses that slug.", "error")
        if not ok:
            flash("Please fill in all fields with a unique slug.", "error")
        else:
            db.execute(
                "UPDATE categories SET slug=?, title=?, subtitle=?, rating=?, prep_time=?, image_url=? WHERE id=?",
                (slug, title, subtitle, rating, prep_time, image_url or None, category_id),
            )
            db.commit()
            flash(f'Category "{title}" updated.', "success")
            return redirect(url_for("admin.categories_list"))

    return render_template("admin/category_form.html", category=category)


@admin_bp.route("/categories/delete/<int:category_id>", methods=["POST"])
@admin_required
def category_delete(category_id):
    db = database.get_db()
    count = db.execute(
        "SELECT COUNT(*) c FROM menu_items WHERE category_id = ?", (category_id,)
    ).fetchone()["c"]
    if count > 0:
        flash("Can't delete a category that still has menu items in it. Move or delete those items first.", "error")
    else:
        db.execute("DELETE FROM categories WHERE id = ?", (category_id,))
        db.commit()
        flash("Category deleted.", "success")
    return redirect(url_for("admin.categories_list"))


# ---------- Offers ----------

@admin_bp.route("/offers")
@admin_required
def offers_list():
    db = database.get_db()
    offers = db.execute("SELECT * FROM offers ORDER BY sort_order, id").fetchall()
    return render_template("admin/offers_list.html", offers=offers)


def _read_offer_form(request):
    heading = request.form.get("heading", "").strip()
    text = request.form.get("text", "").strip()
    cta_label = request.form.get("cta_label", "").strip()
    cta_href = request.form.get("cta_href", "").strip()
    sort_order = request.form.get("sort_order", type=int) or 0
    ok = bool(heading) and bool(text) and bool(cta_label) and bool(cta_href)
    return heading, text, cta_label, cta_href, sort_order, ok


@admin_bp.route("/offers/add", methods=["GET", "POST"])
@admin_required
def offer_add():
    if request.method == "POST":
        heading, text, cta_label, cta_href, sort_order, ok = _read_offer_form(request)
        if not ok:
            flash("Please fill in heading, text, button label, and link.", "error")
        else:
            db = database.get_db()
            db.execute(
                "INSERT INTO offers (heading, text, cta_label, cta_href, sort_order) "
                "VALUES (?, ?, ?, ?, ?)",
                (heading, text, cta_label, cta_href, sort_order),
            )
            db.commit()
            flash(f'Offer "{heading}" added.', "success")
            return redirect(url_for("admin.offers_list"))
    return render_template("admin/offer_form.html", offer=None)


@admin_bp.route("/offers/edit/<int:offer_id>", methods=["GET", "POST"])
@admin_required
def offer_edit(offer_id):
    db = database.get_db()
    offer = db.execute("SELECT * FROM offers WHERE id = ?", (offer_id,)).fetchone()
    if offer is None:
        flash("Offer not found.", "error")
        return redirect(url_for("admin.offers_list"))

    if request.method == "POST":
        heading, text, cta_label, cta_href, sort_order, ok = _read_offer_form(request)
        is_active = 1 if request.form.get("is_active") == "on" else 0
        if not ok:
            flash("Please fill in heading, text, button label, and link.", "error")
        else:
            db.execute(
                "UPDATE offers SET heading=?, text=?, cta_label=?, cta_href=?, sort_order=?, is_active=? "
                "WHERE id=?",
                (heading, text, cta_label, cta_href, sort_order, is_active, offer_id),
            )
            db.commit()
            flash(f'Offer "{heading}" updated.', "success")
            return redirect(url_for("admin.offers_list"))

    return render_template("admin/offer_form.html", offer=offer)


@admin_bp.route("/offers/delete/<int:offer_id>", methods=["POST"])
@admin_required
def offer_delete(offer_id):
    db = database.get_db()
    db.execute("DELETE FROM offers WHERE id = ?", (offer_id,))
    db.commit()
    flash("Offer deleted.", "success")
    return redirect(url_for("admin.offers_list"))


# ---------- Reviews ----------

@admin_bp.route("/reviews")
@admin_required
def reviews_list():
    db = database.get_db()
    reviews = db.execute(
        "SELECT reviews.*, orders.id AS order_ref FROM reviews "
        "JOIN orders ON orders.id = reviews.order_id ORDER BY reviews.id DESC"
    ).fetchall()
    return render_template("admin/reviews_list.html", reviews=reviews)


@admin_bp.route("/reviews/delete/<int:review_id>", methods=["POST"])
@admin_required
def review_delete(review_id):
    db = database.get_db()
    db.execute("DELETE FROM reviews WHERE id = ?", (review_id,))
    db.commit()
    flash("Review removed.", "success")
    return redirect(url_for("admin.reviews_list"))
