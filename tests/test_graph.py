"""The triage loop: happy path, self-correction, and bounded retries.

Every case uses fakes (a scripted extractor, the in-process mock ERP), so the graph,
validation cycle and retry policy are tested with no network or model call.
"""

from invoice_agent.agent import Agent
from invoice_agent.erp import MockErp
from invoice_agent.extraction import FakeExtractor
from invoice_agent.invoice import InvoiceRecord
from invoice_agent.rules import Rules
from invoice_agent.usage import Usage

INVOICE_TEXT = "irrelevant: the fake extractor ignores the text"


def _agent(extractor: FakeExtractor, erp: MockErp) -> Agent:
    return Agent.from_parts(extractor, Rules(), erp, max_extract_attempts=3, max_post_attempts=3)


def test_clean_invoice_posts_first_time(clean_record: InvoiceRecord) -> None:
    agent = _agent(FakeExtractor((clean_record,)), MockErp(failures_before_success=0))
    result = agent.triage(INVOICE_TEXT)
    assert result.status == "posted"
    assert result.attempts == 1
    assert result.receipt is not None
    assert result.receipt.erp_id == "ERP-INV-2026-0001"
    assert result.usage == Usage(input_tokens=0, output_tokens=0)  # fakes spend no tokens


def test_self_correction_repairs_a_bad_extraction(
    broken_total_record: InvoiceRecord, clean_record: InvoiceRecord
) -> None:
    # First extraction is wrong, validation rejects it, the second is clean.
    agent = _agent(
        FakeExtractor((broken_total_record, clean_record)), MockErp(failures_before_success=0)
    )
    result = agent.triage(INVOICE_TEXT)
    assert result.status == "posted"
    assert result.attempts == 2


def test_validation_budget_is_bounded(broken_total_record: InvoiceRecord) -> None:
    # The extractor never recovers; the loop stops after the attempt budget.
    agent = _agent(FakeExtractor((broken_total_record,)), MockErp(failures_before_success=0))
    result = agent.triage(INVOICE_TEXT)
    assert result.status == "failed_validation"
    assert result.attempts == 3
    assert any(error.startswith("total") for error in result.errors)


def test_post_retries_until_it_succeeds(clean_record: InvoiceRecord) -> None:
    agent = _agent(FakeExtractor((clean_record,)), MockErp(failures_before_success=1))
    result = agent.triage(INVOICE_TEXT)
    assert result.status == "posted"
    assert result.post_attempts == 2


def test_post_budget_is_bounded(clean_record: InvoiceRecord) -> None:
    agent = _agent(FakeExtractor((clean_record,)), MockErp(failures_before_success=5))
    result = agent.triage(INVOICE_TEXT)
    assert result.status == "failed_post"
    assert result.post_attempts == 3
    assert result.receipt is None
