"""All talking to Razorpay happens here, so the rest of the code never touches the network."""
import hashlib
import hmac

import requests
from django.conf import settings

BASE_URL = "https://api.razorpay.com/v1"


class GatewayError(Exception):
    pass



def _post(path, payload):
    if not (
        settings.RAZORPAY_KEY_ID
        and settings.RAZORPAY_KEY_SECRET
    ):
        raise GatewayError(
            "Razorpay credentials are not configured."
        )

    try:
        response = requests.post(
            BASE_URL + path,
            json=payload,
            auth=(
                settings.RAZORPAY_KEY_ID,
                settings.RAZORPAY_KEY_SECRET
            ),
            timeout=15,
        )

    except requests.RequestException as error:
        raise GatewayError(
            "Could not connect to Razorpay."
        ) from error

    if response.status_code >= 400:
        try:
            error_data = response.json()

            if not isinstance(error_data, dict):
                raise ValueError("Invalid error response")

            error_details = error_data.get("error", {})

            if not isinstance(error_details, dict):
                error_details = {}

            error_code = error_details.get(
                "code", "UNKNOWN"
            )

            error_description = error_details.get(
                "description",
                "No description provided."
            )

        except (ValueError, AttributeError):
            error_code = "UNKNOWN"
            error_description = "Invalid error response."

        raise GatewayError(
            f"Razorpay HTTP {response.status_code}: "
            f"{error_code} - {error_description}"
        )

    try:
        data = response.json()
    except ValueError as error:
        raise GatewayError(
            "Razorpay returned an invalid JSON response."
        ) from error

    if not isinstance(data, dict):
        raise GatewayError(
            "Razorpay returned an unexpected response."
        )

    return data


def create_order(amount_paise, receipt, notes):
    return _post("/orders", {"amount": amount_paise, "currency": "INR", "receipt": receipt, "notes": notes})

def get_payment(payment_id):
    """
    Retrieve payment details directly from Razorpay.
    This request is made by our Django server, not the browser.
    """

    if not (settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET):
        raise GatewayError("Razorpay keys are missing in .env")

    try:
        response = requests.get(
            f"{BASE_URL}/payments/{payment_id}",
            auth=(
                settings.RAZORPAY_KEY_ID,
                settings.RAZORPAY_KEY_SECRET
            ),
            timeout=15,
        )

    except requests.RequestException as error:
        raise GatewayError(
            f"Could not retrieve payment from Razorpay: {error}"
        )

    if response.status_code >= 400:
        try:
            error_data = response.json()
            error_details = error_data.get("error", {})
            error_code = error_details.get("code", "UNKNOWN")
            error_description = error_details.get(
                "description",
                "No description provided."
            )
        except (ValueError, AttributeError):
            error_code = "UNKNOWN"
            error_description = "Invalid error response."

        raise GatewayError(
            f"Razorpay HTTP {response.status_code}: "
            f"{error_code} - {error_description}"
        )

    try:
        return response.json()
    except ValueError:
        raise GatewayError("Invalid response received from Razorpay.")

def refund(payment_id, amount_paise, notes):
    return _post(f"/payments/{payment_id}/refund", {"amount": amount_paise, "speed": "normal", "notes": notes})


def _sign(secret, message):
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def verify_payment_signature(order_id, payment_id, signature):
    """Razorpay signs 'order_id|payment_id' with our secret key. Only they and we know it."""
    expected = _sign(settings.RAZORPAY_KEY_SECRET, f"{order_id}|{payment_id}".encode())
    return bool(signature) and hmac.compare_digest(expected, signature)  # constant-time compare


def verify_webhook_signature(raw_body, signature):
    """A webhook is signed over the exact raw bytes, with the separate webhook secret."""
    if not settings.RAZORPAY_WEBHOOK_SECRET:
        return False
    expected = _sign(settings.RAZORPAY_WEBHOOK_SECRET, raw_body)
    return bool(signature) and hmac.compare_digest(expected, signature)