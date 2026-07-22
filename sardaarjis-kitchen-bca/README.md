# Kaushik Ji's Kitchen — Online Food Ordering System

A full-stack web application built with **Python (Flask)** and **SQLite**,
developed as a BCA final-year project. It simulates a real restaurant's
online ordering system: customers browse the menu, add items to a cart,
check out, and place orders; an admin panel manages the menu, tracks
orders, and reviews customer messages.

## Objective

To design and implement a database-driven web application demonstrating:
- Relational database design (normalized tables, foreign keys)
- Full CRUD operations (Create, Read, Update, Delete)
- Session-based shopping cart and checkout workflow
- Authentication and access control (admin-only routes)
- Server-side rendering with a templating engine (Jinja2)
- Clean separation of concerns (routes, data access, templates, static assets)

## Tech Stack

| Layer          | Technology              |
|----------------|--------------------------|
| Backend        | Python 3, Flask          |
| Database       | SQLite (via Python's built-in `sqlite3` module — raw SQL, no ORM) |
| Templating     | Jinja2                   |
| Frontend       | HTML5, CSS3              |
| Auth           | Session-based, password hashing via `werkzeug.security` |
| Deployment     | Gunicorn (production WSGI server) |

## Database Design

Eight tables, normalized with foreign-key relationships:

- **categories** — menu categories (Punjabi, Fast Food, Desserts, Pizza, Beverages) — manageable from the admin panel
- **menu_items** — dishes, each linked to a category (`category_id` FK)
- **customers** — registered customer accounts (hashed passwords)
- **orders** — customer orders (optionally linked to `customers` via `user_id`, else guest checkout); stores `email` for real email confirmations
- **order_items** — line items per order, linked to `orders` and `menu_items` (FKs)
- **reviews** — customer ratings & comments per dish per order, one review per (order, item), linked to `orders`/`menu_items`/`customers`
- **offers** — homepage promo banners — manageable from the admin panel
- **contact_messages** — messages submitted via the Contact page
- **admins** — admin login credentials (hashed passwords, never stored in plain text)

Full schema with `CREATE TABLE` statements: see `schema.sql`.

## Features

**Customer-facing**
- Browse menu by category (data-driven — pulled live from the database), with each
  dish showing its live average rating once it has reviews
- Add to cart, update quantities, remove items (cart persisted in the session)
- Optional account creation/login — saved details pre-fill checkout, and logged-in
  customers can view their order history at `/account`. Guest checkout still works.
- Checkout with delivery details (including email) → order saved to the database
- Order confirmation page + real email confirmation + SMS confirmation (see below)
- **Order tracking page** (`/account/orders/<id>`) — see live status and, once an
  order is marked **Delivered**, rate & review each dish (1–5 stars + optional
  comment); reviews can be edited afterwards
- Contact form (messages saved to the database)

**Admin panel** (`/admin`, login required)
- Dashboard with live stats: total menu items, total orders, pending orders, revenue,
  registered customers, messages
- Sales analytics: orders over the last 7 days, best-selling items by quantity sold,
  and revenue by category — all computed with SQL aggregate queries (`GROUP BY`, `SUM`)
- Menu management: add / edit / delete dishes, toggle availability
- **Category management**: add / edit / delete menu categories (title, slug, subtitle,
  rating, prep time) — a category can't be deleted while it still has menu items in it
- **Offer management**: add / edit / delete the promo banners shown on the homepage,
  with a sort order and an active/inactive toggle
- Order management: view all orders, see line-item detail, update order status
  (Pending → Preparing → Out for Delivery → Delivered / Cancelled) — each status
  change sends the customer a real email and an SMS
- **Reviews**: view every customer rating/review across all orders, delete any that
  need moderating
- Customers list: registered users with their order count and total spend
- Contact message inbox

## Email Notifications

Order confirmations and status updates are sent as **real emails** from
`kaushik.official123@gmail.com` via Gmail SMTP (see `mailer.py`). Every new order
also sends a copy to that inbox so the restaurant sees every order as it comes in.
This is optional at dev time — if unconfigured, `mailer.py` simply logs what it
would have sent and the app keeps working normally (no crashes, no blocked checkout).

To enable it for real:
1. Turn on 2-Step Verification on the `kaushik.official123@gmail.com` Google account.
2. Generate an **App Password** at https://myaccount.google.com/apppasswords.
3. Set these environment variables wherever you deploy (e.g. Render → Environment):
   - `MAIL_USERNAME` (defaults to `kaushik.official123@gmail.com` if unset)
   - `MAIL_APP_PASSWORD` (the 16-character App Password — *not* your normal Gmail password)
4. Redeploy — `mailer.py` picks these up automatically.

## SMS Notifications

Order confirmations and status updates are sent via [Twilio](https://www.twilio.com).
This is optional — if unconfigured, `sms.py` simply logs what it would have sent and
the app keeps working normally (no crashes, no blocked checkout).

To enable it for real:
1. Create a Twilio account and get a phone number.
2. Set these environment variables wherever you deploy (e.g. Render → Environment):
   - `TWILIO_ACCOUNT_SID`
   - `TWILIO_AUTH_TOKEN`
   - `TWILIO_FROM_NUMBER` (your Twilio number, e.g. `+15005550006`)
3. Redeploy — `sms.py` picks these up automatically.

## Project Structure
```
app.py              Main Flask app — public routes (home, menu, cart, checkout, contact)
admin.py             Admin blueprint — login, dashboard, menu/category/offer CRUD, orders, reviews, customers, messages
accounts.py           Customer accounts blueprint — register, login, logout, order history, order tracking + reviews
sms.py                Twilio SMS helper (graceful no-op if unconfigured)
mailer.py             Gmail SMTP email helper — order confirmations & status emails (graceful no-op if unconfigured)
database.py          DB connection handling, schema init, seed data
schema.sql           SQL table definitions
templates/           Jinja2 templates (public pages + templates/admin/ for the panel)
static/              style.css (public site), admin.css (admin panel)
requirements.txt      Python dependencies
Procfile / render.yaml   Deployment configs
```

## Setup & Run Locally

1. **Install dependencies** (Python 3.9+ recommended):
   ```
   pip install -r requirements.txt
   ```

2. **Run the app**:
   ```
   python3 app.py
   ```
   The database (`instance/sardaarjis_kitchen.db`) is created automatically
   on first run, complete with sample menu data and a default admin account.

3. **Visit** http://localhost:5000

4. **Admin panel**: http://localhost:5000/admin/login
   - Username: `admin`
   - Password: `admin123`
   - **Change this password** (or add your own admin row) before using this
     anywhere beyond a local demo — see "Resetting the database" below.

## Resetting the Database

To wipe all data and reseed from scratch (useful during development/testing):
```python
from app import app
import database
with app.app_context():
    database.init_db()
```
Or simply delete the `instance/` folder and restart the app — it will be
recreated automatically.

## Deploying (e.g. on Render)

1. Push this project to a GitHub repository.
2. On Render: **New → Web Service**, connect the repo.
3. Build command: `pip install -r requirements.txt`
4. Start command: `gunicorn app:app`
5. Deploy. (The included `render.yaml` does this automatically via Render's
   Blueprint option.)

**Note:** SQLite's file lives on local disk, so on most free-tier hosts the
database resets on redeploy (no persistent disk). That's fine for a project
demo; for a real deployment you'd move to a managed database (e.g. Postgres)
or attach a persistent disk.

## Possible Extensions (for further scope/viva discussion)
- Payment gateway integration
- Pagination for the admin orders/messages lists as data grows
- Order status page for guests (lookup by order ID + phone, no login required)
- Coupon/promo codes at checkout

## Notes on Data
The category ratings and prep times mirror the original reference site.
The individual dish names/prices are representative sample data (the
original site's category pages weren't accessible for scraping) — everything
is stored in and served from the database, and can be freely edited from
the admin panel.
