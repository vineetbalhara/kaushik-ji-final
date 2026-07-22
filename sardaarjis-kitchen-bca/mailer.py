"""
mailer.py — Real email notifications via SMTP (Gmail).

Sends order-confirmation and order-status emails to customers, and a
copy of every new order to the restaurant's inbox, kaushik.official123@gmail.com.

Reads credentials from environment variables so no secrets live in the
code:

    MAIL_USERNAME        the Gmail address emails are sent FROM
                          (defaults to kaushik.official123@gmail.com)
    MAIL_APP_PASSWORD    a 16-character Gmail *App Password* — NOT the
                          normal account password (Gmail requires 2-Step
                          Verification to be enabled, then an App
                          Password generated at
                          myaccount.google.com/apppasswords)
    MAIL_SERVER          defaults to smtp.gmail.com
    MAIL_PORT            defaults to 465 (SMTP over SSL)

If MAIL_APP_PASSWORD isn't set (e.g. running locally for development),
send_email() simply logs what it would have sent and returns False —
it never raises, so a missing/misconfigured mail provider can't break
checkout or the admin panel.

To enable for real: turn on 2-Step Verification on the
kaushik.official123@gmail.com account, generate an App Password, and
set MAIL_USERNAME / MAIL_APP_PASSWORD in your hosting provider's
dashboard (e.g. Render → Environment).
"""
import os
import smtplib
from email.message import EmailMessage

RESTAURANT_EMAIL = "kaushik.official123@gmail.com"

MAIL_USERNAME = os.environ.get("MAIL_USERNAME", RESTAURANT_EMAIL)
MAIL_APP_PASSWORD = os.environ.get("MAIL_APP_PASSWORD")
MAIL_SERVER = os.environ.get("MAIL_SERVER", "smtp.gmail.com")
MAIL_PORT = int(os.environ.get("MAIL_PORT", "465"))


def is_configured():
    return bool(MAIL_USERNAME and MAIL_APP_PASSWORD)


def send_email(to_address, subject, body):
    """Send a plain-text email. Returns True on success, False otherwise
    (including when the mail account isn't configured — expected during
    local dev). Never raises."""
    if not to_address:
        return False

    if not is_configured():
        print(f"[Email skipped — mail account not configured] To: {to_address} | Subject: {subject}\n{body}")
        return False

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"Kaushik Ji's Kitchen <{MAIL_USERNAME}>"
    msg["To"] = to_address
    msg.set_content(body)

    try:
        with smtplib.SMTP_SSL(MAIL_SERVER, MAIL_PORT, timeout=10) as server:
            server.login(MAIL_USERNAME, MAIL_APP_PASSWORD)
            server.send_message(msg)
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
