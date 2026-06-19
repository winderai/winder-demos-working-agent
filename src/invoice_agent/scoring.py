"""Field-level scoring of an extracted record against its known gold record.

The headline eval metric is field accuracy: the fraction of fields the agent got right,
compared directly against the gold the invoice was generated from. No LLM judge is used,
so the number is exact, cheap and free of judge bias (README decision D1).

Header fields (numbers, dates, codes) are compared exactly, money within a penny.
Supplier names are compared case-insensitively because a faithful copy of a header that
prints the name in capitals is not an error. Line items are matched by position; a
missing or hallucinated line counts its fields as wrong, so neither under- nor
over-extraction is silently forgiven.
"""

from dataclasses import dataclass

from invoice_agent.invoice import InvoiceRecord

_MONEY_TOLERANCE = 0.01


@dataclass(frozen=True)
class Scorecard:
    """How many fields the agent got right on one invoice, header and lines apart."""

    header_correct: int
    header_total: int
    line_correct: int
    line_total: int

    @property
    def fields_correct(self) -> int:
        return self.header_correct + self.line_correct

    @property
    def fields_total(self) -> int:
        return self.header_total + self.line_total

    @property
    def is_exact(self) -> bool:
        return self.fields_correct == self.fields_total


class Comparison:
    """Scores one extracted record against the gold it should have reproduced."""

    def __init__(self, extracted: InvoiceRecord | None, gold: InvoiceRecord) -> None:
        self._extracted = extracted
        self._gold = gold

    def score(self) -> Scorecard:
        if self._extracted is None:
            lines = 4 * len(self._gold.line_items)
            return Scorecard(header_correct=0, header_total=8, line_correct=0, line_total=lines)
        header_hits = sum(self._header_checks())
        line_hits, line_total = self._line_score()
        return Scorecard(
            header_correct=header_hits,
            header_total=8,
            line_correct=line_hits,
            line_total=line_total,
        )

    def _header_checks(self) -> tuple[bool, ...]:
        got, gold = self._extracted, self._gold
        return (
            got.invoice_number.strip() == gold.invoice_number.strip(),
            got.issue_date.strip() == gold.issue_date.strip(),
            got.due_date.strip() == gold.due_date.strip(),
            self._same_text(got.supplier, gold.supplier),
            got.currency.strip().upper() == gold.currency.strip().upper(),
            self._same_money(got.subtotal, gold.subtotal),
            self._same_money(got.tax, gold.tax),
            self._same_money(got.total, gold.total),
        )

    def _line_score(self) -> tuple[int, int]:
        got, gold = self._extracted.line_items, self._gold.line_items
        pairs = max(len(got), len(gold))
        correct = 0
        for index in range(pairs):
            if index >= len(got) or index >= len(gold):
                continue
            here, there = got[index], gold[index]
            correct += self._same_text(here.description, there.description)
            correct += self._same_money(here.quantity, there.quantity)
            correct += self._same_money(here.unit_price, there.unit_price)
            correct += self._same_money(here.amount, there.amount)
        return correct, 4 * pairs

    def _same_money(self, left: float, right: float) -> bool:
        return abs(left - right) <= _MONEY_TOLERANCE

    def _same_text(self, left: str, right: str) -> bool:
        return " ".join(left.split()).casefold() == " ".join(right.split()).casefold()
