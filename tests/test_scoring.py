"""Field-level scoring: exact matches, single wrong fields, and missing lines."""

from invoice_agent.invoice import InvoiceRecord
from invoice_agent.scoring import Comparison


def test_identical_record_scores_perfect(clean_record: InvoiceRecord) -> None:
    card = Comparison(clean_record, clean_record).score()
    assert card.is_exact
    assert card.fields_correct == card.fields_total
    assert card.header_total == 8


def test_one_wrong_header_field_costs_exactly_one(clean_record: InvoiceRecord) -> None:
    wrong = clean_record.model_copy(update={"total": 1.0})
    card = Comparison(wrong, clean_record).score()
    assert not card.is_exact
    assert card.header_correct == 7


def test_supplier_capitalisation_is_not_an_error(clean_record: InvoiceRecord) -> None:
    shouty = clean_record.model_copy(update={"supplier": clean_record.supplier.upper()})
    assert Comparison(shouty, clean_record).score().is_exact


def test_money_within_a_penny_is_accepted(clean_record: InvoiceRecord) -> None:
    nudged = clean_record.model_copy(update={"subtotal": clean_record.subtotal + 0.004})
    assert Comparison(nudged, clean_record).score().is_exact


def test_missing_line_item_is_penalised(clean_record: InvoiceRecord) -> None:
    fewer = clean_record.model_copy(update={"line_items": clean_record.line_items[:-1]})
    card = Comparison(fewer, clean_record).score()
    assert card.line_total == 4 * len(clean_record.line_items)
    assert card.line_correct == 4 * (len(clean_record.line_items) - 1)
    assert not card.is_exact


def test_a_record_that_never_extracted_scores_zero(clean_record: InvoiceRecord) -> None:
    card = Comparison(None, clean_record).score()
    assert card.fields_correct == 0
    assert card.header_total == 8
