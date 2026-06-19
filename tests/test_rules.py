"""The validation rules that drive self-correction."""

from invoice_agent.invoice import InvoiceRecord
from invoice_agent.rules import Rules


def test_clean_record_has_no_errors(clean_record: InvoiceRecord) -> None:
    assert Rules().check(clean_record) == ()


def test_total_that_does_not_reconcile_is_caught(broken_total_record: InvoiceRecord) -> None:
    problems = Rules().check(broken_total_record)
    assert any(problem.field == "total" for problem in problems)


def test_subtotal_mismatch_is_caught(clean_record: InvoiceRecord) -> None:
    record = clean_record.model_copy(update={"subtotal": 1.0, "total": 50.4})
    problems = Rules().check(record)
    assert any(problem.field == "subtotal" for problem in problems)


def test_malformed_date_is_caught(clean_record: InvoiceRecord) -> None:
    record = clean_record.model_copy(update={"issue_date": "4 May 2026"})
    problems = Rules().check(record)
    assert any(problem.field == "issue_date" for problem in problems)


def test_due_before_issue_is_caught(clean_record: InvoiceRecord) -> None:
    record = clean_record.model_copy(update={"due_date": "2026-04-01"})
    problems = Rules().check(record)
    assert any("earlier" in problem.message for problem in problems)


def test_missing_supplier_is_caught(clean_record: InvoiceRecord) -> None:
    record = clean_record.model_copy(update={"supplier": "  "})
    problems = Rules().check(record)
    assert any(problem.field == "supplier" for problem in problems)
