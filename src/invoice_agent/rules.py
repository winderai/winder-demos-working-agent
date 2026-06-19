"""Business rules the extracted record must satisfy before it can be posted.

A failed rule is the signal that drives self-correction: the validation messages are
fed back into the next extraction attempt so the model can repair its own mistake.
The rules are deterministic arithmetic and format checks, so no LLM judge is needed.
"""

from dataclasses import dataclass
from datetime import date

from invoice_agent.invoice import InvoiceRecord

# Money fields are floats, so reconciliation is compared within a penny.
TOLERANCE = 0.01


@dataclass(frozen=True)
class ValidationError:
    """A single broken business rule, in language the model can act on."""

    field: str
    message: str

    def describe(self) -> str:
        return f"{self.field}: {self.message}"


class Rules:
    """Checks an :class:`InvoiceRecord` against the finance team's invariants."""

    def check(self, record: InvoiceRecord) -> tuple[ValidationError, ...]:
        """Return every broken rule. An empty tuple means the record is clean."""
        problems: list[ValidationError] = []
        problems.extend(self._required(record))
        problems.extend(self._dates(record))
        problems.extend(self._arithmetic(record))
        return tuple(problems)

    def _required(self, record: InvoiceRecord) -> list[ValidationError]:
        problems: list[ValidationError] = []
        if not record.invoice_number.strip():
            problems.append(ValidationError("invoice_number", "is missing"))
        if not record.supplier.strip():
            problems.append(ValidationError("supplier", "is missing"))
        if len(record.currency.strip()) != 3 or not record.currency.isalpha():
            problems.append(
                ValidationError("currency", "must be a 3-letter ISO 4217 code, e.g. GBP")
            )
        if not record.line_items:
            problems.append(ValidationError("line_items", "must contain at least one line"))
        return problems

    def _dates(self, record: InvoiceRecord) -> list[ValidationError]:
        problems: list[ValidationError] = []
        issue = self._as_date(record.issue_date)
        due = self._as_date(record.due_date)
        if issue is None:
            problems.append(ValidationError("issue_date", "is not a valid ISO date (YYYY-MM-DD)"))
        if due is None:
            problems.append(ValidationError("due_date", "is not a valid ISO date (YYYY-MM-DD)"))
        if issue is not None and due is not None and due < issue:
            problems.append(ValidationError("due_date", "is earlier than the issue date"))
        return problems

    def _arithmetic(self, record: InvoiceRecord) -> list[ValidationError]:
        problems: list[ValidationError] = []
        for index, item in enumerate(record.line_items, start=1):
            expected = round(item.quantity * item.unit_price, 2)
            if abs(item.amount - expected) > TOLERANCE:
                problems.append(
                    ValidationError(
                        f"line_items[{index}].amount",
                        f"is {item.amount}, but quantity x unit_price is {expected}",
                    )
                )
        lines_total = round(sum(item.amount for item in record.line_items), 2)
        if abs(record.subtotal - lines_total) > TOLERANCE:
            problems.append(
                ValidationError(
                    "subtotal", f"is {record.subtotal}, but the line items sum to {lines_total}"
                )
            )
        expected_total = round(record.subtotal + record.tax, 2)
        if abs(record.total - expected_total) > TOLERANCE:
            problems.append(
                ValidationError(
                    "total", f"is {record.total}, but subtotal + tax is {expected_total}"
                )
            )
        return problems

    def _as_date(self, value: str) -> date | None:
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None
