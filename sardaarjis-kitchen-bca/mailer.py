"""
mailer.py — Real email notifications via Brevo's HTTPS email API.

Sends order-confirmation and order-status emails to customers, and a
copy of every new order to the restaurant's inbox, kaushik.official123@gmail.com.

Uses Brevo (brevo.com) instead of raw SMTP because several free hosting
plans (e.g. Render's free web services) block outbound traffic on SMTP
ports 25/465/587. Brevo's API runs over normal HTTPS (port 443), which
is never blocked, so this works on any free host.

Reads credentials from environment variables so no secrets live in the
code:

    BREVO_API_KEY     API key generated at
                       app.brevo.com → Settings → SMTP & API → API Keys
    MAIL_USERNAME      the verified sender address emails come FROM
                       (defaults to kaushik.official123@gmail.com — this
                       address must be verified as a sender in Brevo)

If BREVO_API_KEY isn't set (e.g. running locally for development),
send_email() simply logs what it would have sent and returns False —
it never raises, so a missing/misconfigured mail provider can't break
checkout or the admin panel.

To enable for real: sign up free at brevo.com (no credit card, 300
emails/day forever), verify kaushik.official123@gmail.com as a sender,
generate an API key, and set BREVO_API_KEY in your hosting provider's
dashboard (e.g. Render → Environment).
"""
import os

try:
    import requests
except ImportError:  # pragma: no cover - requests is in requirements.txt
    requests = None

RESTAURANT_EMAIL = "kaushik.official123@gmail.com"

BREVO_API_KEY = os.environ.get("BREVO_API_KEY")
MAIL_USERNAME = os.environ.get("MAIL_USERNAME", RESTAURANT_EMAIL)
BREVO_API_URL = "https://api.brevo.com/v3/smtp/email"


def is_configured():
    return bool(BREVO_API_KEY and requests is not None)


def send_email(to_address, subject, body):
    """Send a plain-text email via Brevo's HTTPS API. Returns True on
    success, False otherwise (including when the mail account isn't
    configured — expected during local dev). Never raises."""
    if not to_address:
        return False

    if not is_configured():
        print(f"[Email skipped — Brevo not configured] To: {to_address} | Subject: {subject}\n{body}")
        return False

    payload = {
        "sender": {"name": "Kaushik Ji's Kitchen", "email": MAIL_USERNAME},
        "to": [{"email": to_address}],
        "subject": subject,
        "textContent": body,
    }
    headers = {
        "accept": "application/json",
        "api-key": BREVO_API_KEY,
        "content-type": "application/json",
    }

    try:
        resp = requests.post(BREVO_API_URL, json=payload, headers=headers, timeout=10)
        if resp.status_code not in (200, 201):
            print(f"[Email failed] {resp.status_code}: {resp.text}")
            return False
        return True
    except Exception as exc:  # network errors, auth failures, etc.
        print(f"[Email error] {exc}")
        return False


def order_confirmation_email(restaurant_name, order, items):
    subject = f"{restaurant_name}: Order #{order['id']} confirmed"
    lines = [f"Hi {order['customer_name']},", "", f"Thanks for your order! Order #{order['id']} has been received.", ""]
    for item in items:
        lines.append(f"  {item['item_name']} x {item['quantity']} — Rs.{item['price'] * item['quantity']}")
    lines += [
        "",
        f"Total: Rs.{order['total_amount']}",
        f"Delivering to: {order['address']}",
        "",
        "We'll email you again as your order status changes.",
        "",
        f"— {restaurant_name}",
    ]
    return subject, "\n".join(lines)


def order_status_email(restaurant_name, order_id, customer_name, status):
    subject = f"{restaurant_name}: Order #{order_id} is now '{status}'"
    body = (
        f"Hi {customer_name},\n\n"
        f"Your order #{order_id} status has been updated to: {status}.\n\n"
        f"— {restaurant_name}"
    )
    return subject, body


def new_order_admin_notice(order, items):
    subject = f"New order #{order['id']} — Rs.{order['total_amount']}"
    lines = [
        f"New order placed by {order['customer_name']} ({order['phone']}).",
        f"Delivery address: {order['address']}", "", "Items:",
    ]
    for item in items:
        lines.append(f"  {item['item_name']} x {item['quantity']} — Rs.{item['price'] * item['quantity']}")
    lines.append("")
    lines.append(f"Total: Rs.{order['total_amount']}")
    return subject, "\n".join(lines)
