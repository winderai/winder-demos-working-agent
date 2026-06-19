"""The mock enterprise resource planning (ERP) webhook the agent posts to.

``MockErp`` is a deterministic stand-in for a real finance system, not a test mock:
it is the demo's downstream service. It is idempotent (posting the same invoice number
twice returns the same receipt, never a duplicate) and can be told to fail a fixed
number of times before succeeding, which exercises the agent's bounded-retry path.
"""

from dataclasses import dataclass
from typing import Protocol

from invoice_agent.invoice import InvoiceRecord


class ErpUnavailable(Exception):
    """Raised when the ERP webhook rejects a post and the agent should retry."""


@dataclass(frozen=True)
class Receipt:
    """Proof the ERP accepted a record."""

    erp_id: str
    invoice_number: str
    status: str


class Erp(Protocol):
    """The post target the agent depends on. Kept small so it is easy to fake."""

    def post(self, record: InvoiceRecord) -> Receipt: ...


class MockErp:
    """In-process ERP webhook with idempotent posts and an injectable failure schedule."""

    def __init__(self, failures_before_success: int) -> None:
        self._remaining_failures = failures_before_success
        self._ledger: dict[str, Receipt] = {}

    def post(self, record: InvoiceRecord) -> Receipt:
        existing = self._ledger.get(record.invoice_number)
        if existing is not None:
            return existing
        if self._remaining_failures > 0:
            self._remaining_failures -= 1
            raise ErpUnavailable("ERP webhook returned a transient error")
        receipt = Receipt(
            erp_id=f"ERP-{record.invoice_number}",
            invoice_number=record.invoice_number,
            status="accepted",
        )
        self._ledger[record.invoice_number] = receipt
        return receipt
