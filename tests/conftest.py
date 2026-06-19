"""Shared record builders for the test suite."""

import pytest

from invoice_agent.invoice import InvoiceRecord, LineItem


def _line(description: str, quantity: float, unit_price: float) -> LineItem:
    return LineItem(
        description=description,
        quantity=quantity,
        unit_price=unit_price,
        amount=round(quantity * unit_price, 2),
    )


@pytest.fixture
def clean_record() -> InvoiceRecord:
    return InvoiceRecord(
        invoice_number="INV-2026-0001",
        issue_date="2026-05-04",
        due_date="2026-06-03",
        supplier="Acme Office Supplies Ltd",
        currency="GBP",
        line_items=[
            _line("A4 printer paper", 10, 4.50),
            _line("Black toner cartridge", 2, 68.00),
            _line("Ergonomic keyboard", 3, 22.00),
        ],
        subtotal=247.00,
        tax=49.40,
        total=296.40,
    )


@pytest.fixture
def broken_total_record(clean_record: InvoiceRecord) -> InvoiceRecord:
    """A record whose total does not reconcile, so validation must reject it."""
    return clean_record.model_copy(update={"total": 999.99})
