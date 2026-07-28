"""
database.py — SQLite connection handling, schema initialization, and seed data.

Uses Python's built-in sqlite3 module directly (no ORM) so the SQL is
explicit and easy to explain in a project viva.
"""
import sqlite3
from pathlib import Path
from werkzeug.security import generate_password_hash
from flask import g, current_app

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "instance" / "sardaarjis_kitchen.db"
SCHEMA_PATH = BASE_DIR / "schema.sql"


def get_db():
    """Return a connection stored on Flask's application context (g)."""
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Drop and recreate all tables, then load seed data. Destructive."""
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        conn.executescript(f.read())
    _seed(conn)
    conn.commit()
    conn.close()


def ensure_db_exists():
    """Create the DB with schema + seed data only if it doesn't exist yet."""
    DB_PATH.parent.mkdir(exist_ok=True)
    if not DB_PATH.exists():
        init_db()


def _seed(conn):
    WC = "https://commons.wikimedia.org/wiki/Special:FilePath/"
    categories = [
        ("punjabi", "Punjabi Food",
         "Traditional flavors from Punjab prepared with authentic recipes and fresh ingredients.",
         "4.8", "30-40 min", WC + "Chicken_makhani.jpg"),
        ("fast-food", "Fast Food Favorites",
         "Quick and delicious options that combine Indian flavors with global fast food favorites.",
         "4.6", "20-30 min", WC + "Chicken_Burger.jpg"),
        ("dessert", "Sweet Delights",
         "Indulge in our sweet treats and traditional Indian desserts that will satisfy your cravings.",
         "4.7", "15-25 min", WC + "Gulab_Jamun.jpg"),
        ("pizza", "Pizza Collection",
         "Delicious handcrafted pizzas with a unique Indian twist that will tantalize your taste buds.",
         "4.5", "25-35 min", WC + "Tandoori_Paneer_Pizza_from_India.jpg"),
        ("beverage", "Refreshing Beverages",
         "Traditional and modern drinks to complement your meal or quench your thirst.",
         "4.7", "10-15 min", WC + "SWEET_LASSY.JPG"),
    ]
    cur = conn.cursor()
    cur.executemany(
        "INSERT INTO categories (slug, title, subtitle, rating, prep_time, image_url) VALUES (?, ?, ?, ?, ?, ?)",
        categories,
    )

    slug_to_id = {r["slug"]: r["id"] for r in conn.execute("SELECT id, slug FROM categories")}

    # Each item's photo is hotlinked from Wikimedia Commons (Special:FilePath,
    # which redirects to the current original file for that filename) so no
    # image assets need to be bundled with the project.
    menu_items = [
        ("punjabi", "Sarso ka Saag & Makki di Roti", "Mustard greens slow-cooked with spices, served with cornmeal flatbread and white butter.", 160, "20% OFF", WC + "Makka_di_roti_sarso_ka_saag_with_makkhan.jpg"),
        ("punjabi", "Paneer Tikka Masala", "Grilled cottage cheese cubes in a rich, creamy tomato-based gravy.", 180, "New", WC + "Paneer_Tikka_Masala.jpg"),
        ("punjabi", "Dal Makhani", "Black lentils and kidney beans simmered overnight with butter and cream.", 150, None, WC + "Dal-Makhani.jpg"),
        ("punjabi", "Amritsari Chole Bhature", "Spiced chickpea curry served with fluffy fried bread.", 130, None, WC + "Chole_bhature.jpg"),
        ("punjabi", "Butter Chicken", "Tandoori chicken in a velvety tomato-butter gravy.", 220, None, WC + "Chicken_makhani.jpg"),
        ("punjabi", "Rajma Chawal", "Kidney bean curry served with steamed basmati rice.", 120, None, WC + "Rajma_Chawal.JPG"),

        ("fast-food", "Chicken Burger", "Juicy chicken patty with fresh vegetables and our special sauce.", 100, "Popular", WC + "Chicken_Burger.jpg"),
        ("fast-food", "Veg Loaded Fries", "Crispy fries topped with cheese, salsa, and jalapenos.", 90, None, WC + "Chili_Cheese_fries_(cropped).jpg"),
        ("fast-food", "Paneer Wrap", "Spiced paneer tikka rolled in a soft tortilla with mint chutney.", 110, None, WC + "Paneer_kathi_roll_homemade.jpg"),
        ("fast-food", "Chicken Momos", "Steamed chicken dumplings served with spicy chutney.", 120, None, WC + "A_plate_of_Chicken_Momos_with_soup.jpg"),
        ("fast-food", "Masala Maggi", "Instant noodles tossed with onions, tomatoes, and Indian spices.", 70, None, WC + "Vegetable_Maggi_Noodles-Home-AndhraPradesh-010.jpg"),
        ("fast-food", "Cheese Chilli Toast", "Grilled bread loaded with cheese and green chillies.", 85, None, WC + "Grilled_cheese_sandwich.jpg"),

        ("dessert", "Dessert Platter", "Assortment of Gulab Jamun, Rasgulla, and Gajar Halwa.", 170, "15% OFF", WC + "Gulab_Jamun.jpg"),
        ("dessert", "Gulab Jamun (4 pcs)", "Soft milk-solid dumplings soaked in rose-cardamom syrup.", 80, None, WC + "Gulab_Jamun.jpg"),
        ("dessert", "Rasmalai", "Soft paneer discs soaked in saffron-infused sweetened milk.", 100, None, WC + "Rasmalai,_Indian_Dessert.jpg"),
        ("dessert", "Gajar Halwa", "Slow-cooked carrot pudding with ghee, nuts, and cardamom.", 90, None, WC + "Gajjar_ka_halwa_(carrot_halwa).JPG"),
        ("dessert", "Kheer", "Traditional rice pudding simmered with milk, sugar, and cardamom.", 70, None, WC + "Kheer_Rice_Pudding_Indian_Sweet_Buffalo_New_York.jpg"),
        ("dessert", "Jalebi", "Crispy, syrup-soaked spirals, a classic Indian sweet.", 60, None, WC + "Jalebi_-_Served_in_a_Plate.JPG"),

        ("pizza", "Paneer Tikka Pizza", "Loaded with spiced paneer tikka, onions, and capsicum.", 220, None, WC + "Tandoori_Paneer_Pizza_from_India.jpg"),
        ("pizza", "Tandoori Chicken Pizza", "Tandoori-marinated chicken with onions and mint drizzle.", 260, None, WC + "Chicken_tandoori_pizza._Amazing..jpg"),
        ("pizza", "Classic Margherita", "Fresh mozzarella, tomato sauce, and basil.", 180, None, WC + "Pizza_Margherita_-_San_Francisco,_CA.jpg"),
        ("pizza", "Chilli Paneer Pizza", "Indo-Chinese chilli paneer on a cheesy base.", 230, None, WC + "Paneer_Pizza.jpg"),
        ("pizza", "Farmhouse Veggie", "Loaded with capsicum, onion, mushroom, and corn.", 200, None, WC + "Pizza.jpg"),
        ("pizza", "Butter Chicken Pizza", "Butter chicken gravy base topped with mozzarella.", 270, None, WC + "Indian_Chicken_Mexicana_Pizza.jpg"),

        ("beverage", "Sweet Lassi", "Creamy yogurt drink sweetened with sugar and cardamom.", 50, "Refreshing", WC + "SWEET_LASSY.JPG"),
        ("beverage", "Masala Chaas", "Spiced buttermilk with roasted cumin and mint.", 40, None, WC + "Masala_chaas.JPG"),
        ("beverage", "Masala Chai", "Classic spiced Indian tea brewed with milk.", 30, None, WC + "Masala_Chai.JPG"),
        ("beverage", "Fresh Lime Soda", "Sweet or salted, a refreshing citrus cooler.", 45, None, WC + "Nimbu_Soda_Or_Lemon_Soda.jpg"),
        ("beverage", "Mango Shake", "Thick milkshake blended with fresh mango pulp.", 80, None, WC + "Mango_shake.jpg"),
        ("beverage", "Cold Coffee", "Chilled coffee blended with milk and ice cream.", 90, None, WC + "Homemade_Cold_Coffee(Indian_Style)-_Kolkata.jpg"),
    ]
    cur.executemany(
        "INSERT INTO menu_items (category_id, name, description, price, badge, image_url) VALUES (?, ?, ?, ?, ?, ?)",
        [(slug_to_id[slug], name, desc, price, badge, image_url)
         for slug, name, desc, price, badge, image_url in menu_items],
    )

    # Seed customer reviews so every menu item shows a star rating out of 5
    # on the storefront. Three "delivered" orders are created first (reviews
    # require a real order_id via foreign key), then each menu item gets
    # three reviews with varied ratings so the average looks realistic.
    name_to_id = {r["name"]: r["id"] for r in conn.execute("SELECT id, name FROM menu_items")}

    review_customers = [
        ("Ritika Sharma", "9876543210", "ritika.s@example.com", "Malviya Nagar, Jaipur"),
        ("Aman Verma", "9812345678", "aman.v@example.com", "C-Scheme, Jaipur"),
        ("Priya Nair", "9900112233", "priya.n@example.com", "Vaishali Nagar, Jaipur"),
    ]
    review_order_ids = []
    for cust_name, phone, email, addr in review_customers:
        cur.execute(
            "INSERT INTO orders (customer_name, phone, email, address, total_amount, payment_method, status) "
            "VALUES (?, ?, ?, ?, ?, 'COD', 'Delivered')",
            (cust_name, phone, email, addr, 500),
        )
        review_order_ids.append(cur.lastrowid)

    review_comments = [
        "Absolutely loved it, tasted so authentic!",
        "Good flavor but could be a bit hotter on delivery.",
        "One of the best I've had, will order again.",
        "Portion size was generous, great value.",
        "Tasty, though slightly too salty for my liking.",
        "Perfectly spiced, reminded me of home cooking.",
        "Decent taste, packaging was neat.",
        "Fantastic! Exceeded my expectations.",
        "Pretty good, arrived warm and fresh.",
        "Nice dish, would recommend to friends.",
    ]

    # (item name, [rating from order 1, order 2, order 3])
    item_ratings = [
        ("Sarso ka Saag & Makki di Roti", [5, 3, 4]),
        ("Paneer Tikka Masala", [4, 5, 5]),
        ("Dal Makhani", [5, 3, 4]),
        ("Amritsari Chole Bhature", [3, 4, 5]),
        ("Butter Chicken", [3, 4, 5]),
        ("Rajma Chawal", [5, 4, 5]),
        ("Chicken Burger", [5, 3, 5]),
        ("Veg Loaded Fries", [5, 4, 4]),
        ("Paneer Wrap", [5, 4, 3]),
        ("Chicken Momos", [3, 5, 5]),
        ("Masala Maggi", [5, 5, 5]),
        ("Cheese Chilli Toast", [5, 4, 5]),
        ("Dessert Platter", [5, 5, 5]),
        ("Gulab Jamun (4 pcs)", [5, 5, 3]),
        ("Rasmalai", [4, 4, 3]),
        ("Gajar Halwa", [4, 4, 4]),
        ("Kheer", [5, 4, 4]),
        ("Jalebi", [4, 4, 5]),
        ("Paneer Tikka Pizza", [5, 5, 4]),
        ("Tandoori Chicken Pizza", [5, 4, 4]),
        ("Classic Margherita", [5, 5, 5]),
        ("Chilli Paneer Pizza", [5, 5, 5]),
        ("Farmhouse Veggie", [4, 3, 4]),
        ("Butter Chicken Pizza", [4, 4, 5]),
        ("Sweet Lassi", [5, 4, 5]),
        ("Masala Chaas", [4, 5, 4]),
        ("Masala Chai", [4, 4, 5]),
        ("Fresh Lime Soda", [4, 5, 5]),
        ("Mango Shake", [4, 4, 5]),
        ("Cold Coffee", [5, 3, 3]),
    ]

    comment_i = 0
    for item_name, ratings in item_ratings:
        item_id = name_to_id[item_name]
        for idx, rating in enumerate(ratings):
            order_id = review_order_ids[idx]
            cust_name = review_customers[idx][0]
            cur.execute(
                "INSERT INTO reviews (order_id, menu_item_id, customer_name, item_name, rating, comment) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (order_id, item_id, cust_name, item_name, rating, review_comments[comment_i % len(review_comments)]),
            )
            comment_i += 1

    # Default admin account — CHANGE THIS PASSWORD before any real deployment.
    cur.execute(
        "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
        ("admin", generate_password_hash("admin123")),
    )

    # Homepage promo banners — editable later from the admin "Offers" page.
    offers = [
        ("Friday Special Offer!",
         "Celebrate the flavors of Punjab with our special Friday offer. Order any two "
         "main course items and get a complimentary dessert of your choice. Valid today only!",
         "Order Now", "/punjabi", 1),
        ("Family Feast Offer",
         "Order for the whole family and get 20% off on any order above ₹999. "
         "Perfect for family dinners and weekend get-togethers.",
         "Order for the Family", "/punjabi", 2),
        ("First Order? Welcome Aboard!",
         "New to Kaushik Ji's Kitchen? Get flat 15% off on your first order. "
         "Sign up and use code WELCOME15 at checkout.",
         "Sign Up & Order", "/register", 3),
    ]
    cur.executemany(
        "INSERT INTO offers (heading, text, cta_label, cta_href, sort_order) "
        "VALUES (?, ?, ?, ?, ?)",
        offers,
    )


def init_app(app):
    app.teardown_appcontext(close_db)
