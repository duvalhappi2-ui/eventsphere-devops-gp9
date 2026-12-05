"""Signed QR tokens for tickets.

The QR code never contains the raw ticket id. It contains a token signed
with the project's SECRET_KEY (django.core.signing). If someone edits the
token, the signature no longer matches and the check-in refuses it.
"""
from io import BytesIO

import qrcode
from django.core import signing

SALT = "eventsphere.ticket"


def make_ticket_token(ticket):
    return signing.dumps({"ticket_code": str(ticket.ticket_code)}, salt=SALT)


def read_ticket_token(token):
    """Return the ticket_code inside the token.

    Raises django.core.signing.BadSignature if the token was tampered with.
    """
    data = signing.loads(token, salt=SALT)
    return data["ticket_code"]


def make_qr_png(text):
    image = qrcode.make(text)
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
