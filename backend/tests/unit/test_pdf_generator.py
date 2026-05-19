"""Unit tests for app/services/pdf_generator.py.

Tests:
  (a) generate_invoice returns bytes that start with the PDF magic header
  (b) generate_cargo_label returns bytes that start with the PDF magic header
  (c) Both functions handle None optional fields without raising
  (d) generate_invoice includes order with zero items (empty items list)
  (e) _tr() transliterates Turkish characters correctly
  (f) _money() formats cents to TL string correctly
"""

from __future__ import annotations

import pytest

from app.services.pdf_generator import _money, _tr, generate_cargo_label, generate_invoice

_SAMPLE_ORDER = {
    "external_id": "ORD-TEST-001",
    "order_date": "2026-05-14T10:00:00+00:00",
    "customer_email": "test@example.com",
    "status": "teslim edildi",
    "shipping_city": "İstanbul",
    "shipping_district": "Kadıköy",
    "subtotal_cents": 45000,
    "shipping_fee_cents": 2999,
    "discount_amount_cents": 1000,
    "total_cents": 46999,
    "cargo_company": "Yurtiçi",
    "tracking_number": "TR123456789",
    "items": [
        {
            "product_name_snapshot": "Lavanta Aromaterapi Mumu",
            "quantity": 2,
            "unit_price_cents": 18000,
            "subtotal_cents": 36000,
        },
        {
            "product_name_snapshot": "Gül Yağı Sabunu",
            "quantity": 1,
            "unit_price_cents": 9000,
            "subtotal_cents": 9000,
        },
    ],
}

_PDF_MAGIC = b"%PDF-"


def test_generate_invoice_returns_pdf_bytes():
    result = generate_invoice(_SAMPLE_ORDER)
    assert isinstance(result, bytes)
    assert result[:5] == _PDF_MAGIC


def test_generate_cargo_label_returns_pdf_bytes():
    result = generate_cargo_label(_SAMPLE_ORDER)
    assert isinstance(result, bytes)
    assert result[:5] == _PDF_MAGIC


def test_generate_invoice_non_empty():
    result = generate_invoice(_SAMPLE_ORDER)
    assert len(result) > 1024  # a real PDF is always more than 1 KB


def test_generate_cargo_label_non_empty():
    result = generate_cargo_label(_SAMPLE_ORDER)
    assert len(result) > 512


def test_generate_invoice_empty_items():
    """Invoice generator must not crash when items list is empty."""
    order = {**_SAMPLE_ORDER, "items": []}
    result = generate_invoice(order)
    assert result[:5] == _PDF_MAGIC


def test_generate_invoice_none_optional_fields():
    """Optional fields (shipping_city, shipping_district, discount) may be None/0."""
    order = {
        **_SAMPLE_ORDER,
        "shipping_city": None,
        "shipping_district": None,
        "shipping_fee_cents": 0,
        "discount_amount_cents": 0,
    }
    result = generate_invoice(order)
    assert result[:5] == _PDF_MAGIC


def test_generate_cargo_label_none_optional_fields():
    """Cargo label must not crash when city/district/tracking are None."""
    order = {
        **_SAMPLE_ORDER,
        "shipping_city": None,
        "shipping_district": None,
        "tracking_number": None,
        "cargo_company": None,
    }
    result = generate_cargo_label(order)
    assert result[:5] == _PDF_MAGIC


def test_tr_transliterates_turkish_chars():
    assert _tr("ğüşıöçĞÜŞİÖÇ") == "gusiocGUSIOC"


def test_tr_leaves_ascii_unchanged():
    assert _tr("Hello World") == "Hello World"


def test_money_formats_correctly():
    assert _money(100000) == "1,000.00 TL"
    assert _money(99) == "0.99 TL"
    assert _money(0) == "0.00 TL"
    assert _money(25986) == "259.86 TL"
