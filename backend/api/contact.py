"""Sends contact form messages to the Manupub inbox through Resend."""

import json
import logging
import os
from typing import Annotated, Literal
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from pydantic import BaseModel, ConfigDict, StringConstraints

from ..jobs.store import Problem, digest

TOPICS = {
    "fix": "Fix My EPUB",
    "customize": "Customize My EPUB",
    "marketing": "Book Marketing",
    "other": "Something Else",
}


def line(maximum, pattern):
    return Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=maximum, pattern=pattern
        ),
    ]


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # The name and email reach message headers, so neither may hold line breaks.
    name: line(100, r"^[^\x00-\x1f\x7f\u0085\u2028\u2029]+$")
    email: line(
        254, r"^[^\s@<>(),;:\x22\\]+@[^\s@<>(),;:\x22\\]+\.[^\s@<>(),;:\x22\\]+$"
    )
    topic: Literal["fix", "customize", "marketing", "other"]
    message: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)
    ]
    turnstileToken: Annotated[str, StringConstraints(max_length=2048)]


def configured():
    return bool(os.getenv("RESEND_API_KEY"))


def send(form):
    """Nothing is stored here, and only a status code is ever logged."""
    topic = TOPICS[form.topic]
    body = json.dumps(
        {
            "from": os.getenv(
                "MANUPUB_CONTACT_FROM", "Manupub Contact Form <form@manupub.com>"
            ),
            "to": [os.getenv("MANUPUB_CONTACT_TO", "contact@manupub.com")],
            "reply_to": form.email,
            "subject": f"{topic}: {form.name}",
            "text": f"Name: {form.name}\nEmail: {form.email}\nTopic: {topic}\n\n"
            + form.message,
        }
    ).encode()
    request = Request(
        "https://api.resend.com/emails",
        data=body,
        headers={
            "Authorization": "Bearer " + os.environ["RESEND_API_KEY"],
            "Content-Type": "application/json",
            # Resend refuses requests without one.
            "User-Agent": "manupub/1.0",
            # Trying the same message again within a day sends it once.
            "Idempotency-Key": digest(body),
        },
    )
    try:
        with urlopen(request, timeout=10) as response:
            response.read(16384)
    except OSError as exc:
        status = exc.code if isinstance(exc, HTTPError) else "unreachable"
        logging.getLogger("uvicorn.error").error("contact_failed %s", status)
        raise Problem(503, "contact", "Message not sent.") from exc
