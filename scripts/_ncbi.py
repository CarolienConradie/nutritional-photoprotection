"""Shared NCBI E-utilities identity and rate limiting.

NCBI asks every automated caller to identify itself with `tool` and `email` so it can
contact you before blocking you. That was already being done, but from nine separate
definitions carrying two different email addresses and two different tool names, which
defeats the point of identifying yourself consistently.

Rate limits: 3 requests/second without an API key, 10 with one. A key is free, needs no
card, and is created from an NCBI account at
https://www.ncbi.nlm.nih.gov/account/settings/. Set NCBI_API_KEY to use it; nothing here
requires one.

The contact email comes from NCBI_EMAIL and is left out of every request when it is
unset; no address is written into the code.

Imported as `from _ncbi import ...` -- these scripts are run as `python3 scripts/x.py`, so
their own directory is on sys.path.
"""
from __future__ import annotations

import os

TOOL_NAME = "nutritional-photoprotection"
CONTACT_EMAIL = os.environ.get("NCBI_EMAIL") or None
API_KEY = os.environ.get("NCBI_API_KEY") or None


def tool_params() -> dict[str, str]:
    """The identifying parameters to merge into every E-utilities request."""
    params = {"tool": TOOL_NAME}
    if CONTACT_EMAIL:
        params["email"] = CONTACT_EMAIL
    if API_KEY:
        params["api_key"] = API_KEY
    return params


def request_interval() -> float:
    """Seconds to wait between requests, comfortably inside the published limit.

    0.34 s is just under 3/second; 0.11 s is just under 10/second. Both leave headroom, and
    the retry backoff in each script handles a 429 if one arrives anyway.
    """
    return 0.11 if API_KEY else 0.34


def user_agent() -> str:
    """For the plain-HTTP fetchers that are not hitting E-utilities."""
    contact = f"; {CONTACT_EMAIL}" if CONTACT_EMAIL else ""
    return f"{TOOL_NAME}/1.0 (systematic review{contact})"
