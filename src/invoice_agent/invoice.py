"""The structured record the agent extracts from an invoice.

These are also the LLM's structured-output schema: the extraction step is bound to
``InvoiceRecord`` so the model must return exactly these fields. Dates are kept as
strings (not ``date``) on purpose, so a malformed date survives extraction and is
caught by the validation rules instead, which is what drives the self-correction loop.
"""

from pydantic import BaseModel, ConfigDict


class LineItem(BaseModel):
    """One billed line on an invoice."""

    model_config = ConfigDict(frozen=True)

    description: str
    quantity: float
    unit_price: float
    amount: float


class InvoiceRecord(BaseModel):
    """The clean, structured invoice a finance team needs from the raw text."""

    model_config = ConfigDict(frozen=True)

    invoice_number: str
    issue_date: str
    due_date: str
    supplier: str
    currency: str
    line_items: list[LineItem]
    subtotal: float
    tax: float
    total: float
