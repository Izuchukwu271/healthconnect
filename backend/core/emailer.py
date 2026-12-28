"""E-mail delivery: the external service behind notifications (FR-ERP-04)."""
import logging

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction

logger = logging.getLogger(__name__)


def email_users(users, subject, message):
    """Send one message per user, after the database transaction commits.

    A failing mail server must never break a clinical or stock workflow.
    """
    addresses = [u.email for u in users if u.email]
    if not addresses or not settings.EMAIL_NOTIFICATIONS:
        return

    def send():
        for address in addresses:  # one by one: recipients never see each other
            try:
                send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [address])
            except Exception:
                logger.exception("E-mail notification failed")

    transaction.on_commit(send)
