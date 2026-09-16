import pytest
import re

from models import ShippingAddress
from pdf_service import build_print_cover_pdf, build_print_interior_pdf, pdf_md5sum
from print_orders import calculate_costs, validate_shipping_address
from prodigi_service import ProdigiService


def _pdf_page_count(pdf_bytes: bytes) -> int:
    return len(re.findall(rb"/Type /Page\b", pdf_bytes))


def test_calculate_costs_supported_page_counts():
    costs = calculate_costs(10, 2)
    assert costs["base_price"] == 13.0
    assert costs["shipping_price"] == 7.6
    assert costs["retail_unit_price"] == 34.99
    assert costs["retail_total"] == 69.98


def test_calculate_costs_rejects_invalid_page_count():
    with pytest.raises(ValueError):
        calculate_costs(7, 1)


def test_validate_shipping_address_requires_us_state():
    address = ShippingAddress(
        name="John Doe",
        street1="123 Main St",
        city="Charlotte",
        state_code="",
        country_code="US",
        postcode="28202",
    )
    with pytest.raises(ValueError):
        validate_shipping_address(address)


def test_pdf_generation_for_print_formats():
    book = {
        "title": "Sample Book",
        "subtitle": "Subtitle",
        "cover_image": "",
        "pages": [{"page_number": 1, "text": "Page 1 text"}, {"page_number": 2, "text": "Page 2 text"}],
        "closing_blessing": "Blessing",
    }
    interior = build_print_interior_pdf(book, 5)
    cover = build_print_cover_pdf(book)
    assert interior.startswith(b"%PDF")
    assert cover.startswith(b"%PDF")
    assert _pdf_page_count(interior) == 5
    assert _pdf_page_count(cover) == 1
    assert len(pdf_md5sum(interior)) == 32
    assert len(pdf_md5sum(cover)) == 32


def test_parse_prodigi_webhook_event():
    payload = {
        "event_type": "PRINT_JOB_STATUS_CHANGED",
        "data": {
            "id": "pj_123",
            "external_id": "print-abc",
            "status": "SHIPPED",
            "tracking": {"tracking_number": "1Z123"},
        },
    }
    event = ProdigiService.parse_status_event(payload)
    assert event is not None
    assert event["job_id"] == "pj_123"
    assert event["external_id"] == "print-abc"
    assert event["status"] == "SHIPPED"
    assert event["tracking_info"]["tracking_number"] == "1Z123"


def test_parse_prodigi_webhook_event_alternate_payload_shapes():
    payload = {
        "eventType": "PRINT_JOB_STATUS_CHANGED",
        "print_job": {
            "print_job_id": "pj_456",
            "external_id": "print-def",
            "status": "DELIVERED",
            "tracking_info": {"carrier": "UPS"},
        },
    }
    event = ProdigiService.parse_status_event(payload)
    assert event is not None
    assert event["event_type"] == "PRINT_JOB_STATUS_CHANGED"
    assert event["job_id"] == "pj_456"
    assert event["external_id"] == "print-def"
    assert event["status"] == "DELIVERED"
    assert event["tracking_info"]["carrier"] == "UPS"


def test_parse_prodigi_webhook_event_top_level_event_key():
    payload = {
        "event": "PRINT_JOB_STATUS_CHANGED",
        "id": "pj_789",
        "external_id": "print-ghi",
        "status": "IN_PRODUCTION",
        "tracking_info": {"tracking_number": "TRACK-1"},
    }
    event = ProdigiService.parse_status_event(payload)
    assert event is not None
    assert event["job_id"] == "pj_789"
    assert event["external_id"] == "print-ghi"
    assert event["status"] == "IN_PRODUCTION"
    assert event["tracking_info"]["tracking_number"] == "TRACK-1"
