"""The logo fetch, against a site that is never really contacted."""

from __future__ import annotations

import io
from email.message import Message

import pytest

from newspulse import logos

PNG = b"\x89PNG small mark"


class _Response(io.BytesIO):
    def __init__(self, body: bytes, content_type: str):
        super().__init__(body)
        self.headers = Message()
        self.headers["Content-Type"] = content_type


@pytest.fixture
def site(monkeypatch):
    """Serve ``pages`` (url -> body, content type) in place of the network."""
    pages: dict[str, tuple[bytes, str]] = {}

    def _open(request, timeout):
        if request.full_url not in pages:
            raise OSError("not found")
        return _Response(*pages[request.full_url])

    monkeypatch.setattr(logos, "_reachable", lambda url: url)
    monkeypatch.setattr(logos._OPENER, "open", _open)
    return pages


def test_a_page_over_the_limit_still_yields_the_icon_in_its_head(site):
    head = b'<html><head><link href="https://cdn.example/icon.png" rel="icon"></head>'
    site["https://firma.example"] = (head + b"x" * 1_100_000, "text/html")
    site["https://cdn.example/icon.png"] = (PNG, "image/png")

    assert logos.fetch_logo("firma.example").startswith("data:image/png;base64,")


def test_an_oversized_image_is_refused_rather_than_cut(site):
    site["https://firma.example"] = (
        b'<head><link rel="icon" href="/big.png"></head>', "text/html")
    site["https://firma.example/big.png"] = (PNG + b"x" * logos._MAX_BYTES, "image/png")

    assert logos.fetch_logo("firma.example") is None
