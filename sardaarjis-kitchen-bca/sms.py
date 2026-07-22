"""
sms.py — SMS notifications via Twilio.

Sends order-confirmation and status-update texts to customers. Reads
credentials from environment variables so no secrets live in the code:

    TWILIO_ACCOUNT_SID
    TWILIO_AUTH_TOKEN
    TWILIO_FROM_NUMBER   (a Twilio phone number, e.g. "+15005550006")

If these aren't set (e.g. running locally for development, or in an
environment with no outbound network access), send_sms() simply logs
what it would have sent and returns False — it never raises, so a
missing/misconfigured SMS provider can't break checkout or the admin
panel.

To enable for real: sign up at twilio.com, buy/verify a number, and set
the three environment variables above in your hosting provider's
dashboard (e.g. Render → Environment).
"""
import os

try:
    import requests
except ImportError:  # pragma: no cover - requests is in requirements.txt
    requests = None

TWILIO_ACCOUNT_SID = os.environ.get("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN")
TWILIO_FROM_NUMBER = os.environ.get("TWILIO_FROM_NUMBER")


def is_configured():
    return bool(TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN and TWILIO_FROM_NUMBER)


def send_sms(to_number, message):
    """Send an SMS. Returns True on success, False otherwise (including
    when Twilio isn't configured — this is expected during local dev)."""
    if not to_number:
        return False

    if not is_configured() or requests is None:
        print(f"[SMS skipped — Twilio not configured] To: {to_number} | {message}")
        return False

    url = f"https://api.twilio.com/2010-04-01/Accounts/{TWILIO_ACCOUNT_SID}/Messages.json"
    try:
        resp = requests.post(
            url,
            data={"To": to_number, "From": TWILIO_FROM_NUMBER, "Body": message},
            auth=(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN),
            timeout=10,
        )
        if resp.status_code not in (200, 201):
            print(f"[SMS failed] {resp.status_code}: {resp.text}")
            return False
        return True
    except Exception as exc:  # network errors, timeouts, etc.
        print(f"[SMS error] {exc}")
        return False


def order_confirmation_message(restaurant_name, order_id, total):
    return (
        f"{restaurant_name}: Your order #{order_id} has been placed! "
        f"Total: Rs.{total}. We'll text you when it's out for delivery."
    )


def order_status_message(restaurant_name, order_id, status):
    return f"{restaurant_name}: Your order #{order_id} is now '{status}'."
