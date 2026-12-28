"""Payment providers. The rest of the code only talks to this small interface.

- MockProvider: no account needed; used for tests and demos.
- NotchPayProvider: Notch Pay aggregator (MTN MoMo / Orange Money, sandbox with pk_test_ keys).
"""
import hashlib
import hmac

import requests
from django.conf import settings

CHANNELS = {"mtn": "cm.mtn", "orange": "cm.orange"}
SUCCESS = {"complete", "completed", "successful", "success"}
FAILED = {"failed", "canceled", "cancelled", "expired", "abandoned"}


class ProviderError(Exception):
    """The provider could not be reached or refused the request."""


def hmac_hex(key, raw_body):
    return hmac.new(key.encode(), raw_body, hashlib.sha256).hexdigest()


class MockProvider:
    name = "mock"

    def initiate(self, payment, phone, operator):
        return {"provider_reference": f"mock_{payment.merchant_reference[:16]}"}

    def fetch_status(self, payment):
        return {"status": payment.mock_outcome or "pending", "amount": payment.amount,
                "currency": settings.PAYMENT_CURRENCY}

    def sign(self, raw_body):
        return hmac_hex(settings.SECRET_KEY, raw_body)

    def verify_webhook(self, raw_body, signature):
        return bool(signature) and hmac.compare_digest(self.sign(raw_body), signature)


def normalize(status):
    status = (status or "").lower()
    if status in SUCCESS:
        return "successful"
    if status in FAILED:
        return "failed"
    return "pending"


class NotchPayProvider:
    name = "notchpay"
    timeout = 15

    def _headers(self):
        # Notch Pay expects the raw key in Authorization (no "Bearer").
        return {"Authorization": settings.NOTCHPAY_PUBLIC_KEY, "Content-Type": "application/json",
                "Accept": "application/json"}

    def _call(self, method, path, **kwargs):
        try:
            response = requests.request(method, f"{settings.NOTCHPAY_BASE_URL}{path}",
                                        headers=self._headers(), timeout=self.timeout, **kwargs)
            data = response.json()
        except (requests.RequestException, ValueError) as error:
            raise ProviderError("Payment provider unreachable.") from error
        if response.status_code >= 400:
            raise ProviderError(data.get("message") or "Payment provider refused the request.")
        return data

    def initiate(self, payment, phone, operator):
        created = self._call("POST", "/payments", json={
            "amount": payment.amount, "currency": settings.PAYMENT_CURRENCY,
            "description": f"Laboratory bill {payment.bill.request.request_number}",
            "reference": payment.merchant_reference, "customer": {"phone": phone}})
        reference = created["transaction"]["reference"]
        self._call("POST", f"/payments/{reference}", json={
            "channel": CHANNELS[operator], "data": {"phone": phone}})
        return {"provider_reference": reference}

    def fetch_status(self, payment):
        data = self._call("GET", f"/payments/{payment.provider_reference}")
        tx = data.get("transaction", {})
        return {"status": tx.get("status"), "amount": tx.get("amount"),
                "currency": tx.get("currency")}

    def verify_webhook(self, raw_body, signature):
        if not signature or not settings.NOTCHPAY_HASH_KEY:
            return False
        return hmac.compare_digest(hmac_hex(settings.NOTCHPAY_HASH_KEY, raw_body), signature)


def get_provider():
    return NotchPayProvider() if settings.PAYMENT_PROVIDER == "notchpay" else MockProvider()
