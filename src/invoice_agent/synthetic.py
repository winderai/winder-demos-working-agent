"""A seeded, public, synthetic invoice corpus for the held-out evaluation.

Each :class:`Sample` is a raw invoice text paired with the exact :class:`InvoiceRecord`
it was rendered from, so field-level extraction accuracy is scored by direct comparison
with no LLM judge (README decision D1). The corpus is a pure function of its seed and
count: it regenerates identically, carries no real-world entities or PII, and every gold
record reconciles under the business rules by construction.

The variety is deliberate. Invoices differ in layout, currency, date wording and number
formatting (thousands separators, currency symbols), because normalising that mess into
clean ISO fields is exactly the extraction work the agent exists to do.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from random import Random

from invoice_agent.invoice import InvoiceRecord, LineItem

_SUPPLIERS = (
    ("Northwind Trading Co", "500 Market Street, Boston, MA 02109, USA"),
    ("Acme Office Supplies Ltd", "123 Industrial Estate, Leeds, LS1 4AB, UK"),
    ("Pemberton Logistics Ltd", "8 Wharf Road, Bristol, BS1 6TY, UK"),
    ("Helvetia Components GmbH", "Bahnhofstrasse 12, 8001 Zurich, Switzerland"),
    ("Lumen Print Solutions", "44 Rue de Rivoli, 75004 Paris, France"),
    ("Granite State Hardware", "27 Elm Street, Manchester, NH 03101, USA"),
    ("Brightline Stationers Ltd", "9 Canal Wharf, Birmingham, B1 2JB, UK"),
    ("Aurora Lab Supplies", "150 Kendall Square, Cambridge, MA 02142, USA"),
)

_CUSTOMERS = (
    "Northgate Analytics Ltd",
    "Tessaract Software Inc",
    "Harbour & Vine Consulting",
    "Meridian Health Trust",
    "Castleforge Properties",
)

_ITEMS = (
    ("A4 printer paper, 80gsm (ream)", 3.0, 8.0),
    ("Black toner cartridge, model TN-2420", 45.0, 95.0),
    ("Ergonomic wired keyboard", 15.0, 40.0),
    ("USB-C docking station", 60.0, 180.0),
    ("Industrial label rolls (box of 6)", 18.0, 45.0),
    ("Thermal label printer, desktop", 120.0, 320.0),
    ("Nitrile examination gloves (box of 100)", 6.0, 18.0),
    ("Stainless steel shelving unit", 75.0, 240.0),
    ("LED panel light, 600x600mm", 22.0, 70.0),
    ("Heavy-duty packing tape (pack of 12)", 9.0, 28.0),
    ("Conference webcam, 1080p", 40.0, 130.0),
    ("Whiteboard markers (pack of 10)", 4.0, 12.0),
)

# iso code, symbol, tax label as printed, tax rate
_CURRENCIES = (
    ("GBP", "£", "VAT @ 20%", 0.20),
    ("USD", "$", "Sales tax (6.25%)", 0.0625),
    ("EUR", "€", "VAT @ 19%", 0.19),
)

_TERMS = (14, 30, 45, 60)
_FIRST_ISSUE = date(2026, 1, 1)


@dataclass(frozen=True)
class Sample:
    """One synthetic invoice: the raw text the agent reads and its exact gold record."""

    text: str
    gold: InvoiceRecord


class SyntheticInvoices:
    """A reproducible corpus of invoices, a pure function of (seed, count)."""

    def __init__(self, seed: int, count: int) -> None:
        self._seed = seed
        self._count = count

    def all(self) -> tuple[Sample, ...]:
        rng = Random(self._seed)
        return tuple(self._one(rng, index) for index in range(self._count))

    def _one(self, rng: Random, index: int) -> Sample:
        supplier, address = _SUPPLIERS[rng.randrange(len(_SUPPLIERS))]
        customer = _CUSTOMERS[rng.randrange(len(_CUSTOMERS))]
        iso, symbol, tax_label, rate = _CURRENCIES[rng.randrange(len(_CURRENCIES))]
        issue = _FIRST_ISSUE + timedelta(days=rng.randint(0, 300))
        due = issue + timedelta(days=rng.choice(_TERMS))
        number = self._number(rng, index)
        items = self._line_items(rng)
        subtotal = round(sum(item.amount for item in items), 2)
        tax = round(subtotal * rate, 2)
        total = round(subtotal + tax, 2)
        gold = InvoiceRecord(
            invoice_number=number,
            issue_date=issue.isoformat(),
            due_date=due.isoformat(),
            supplier=supplier,
            currency=iso,
            line_items=list(items),
            subtotal=subtotal,
            tax=tax,
            total=total,
        )
        style = rng.randrange(3)
        date_style = rng.randrange(3)
        issue_text = self._date(issue, date_style)
        due_text = self._date(due, date_style)
        text = self._render(style, gold, address, customer, symbol, tax_label, issue_text, due_text)
        return Sample(text=text, gold=gold)

    def _number(self, rng: Random, index: int) -> str:
        serial = 1000 + index * 7 + rng.randint(0, 6)
        style = rng.randrange(3)
        if style == 0:
            return f"INV-2026-{serial:04d}"
        if style == 1:
            return f"{serial}-A"
        return f"2026/{serial}"

    def _line_items(self, rng: Random) -> tuple[LineItem, ...]:
        chosen = rng.sample(_ITEMS, rng.randint(1, 5))
        items = []
        for description, low, high in chosen:
            quantity = float(rng.randint(1, 12))
            unit_price = round(rng.uniform(low, high), 2)
            items.append(
                LineItem(
                    description=description,
                    quantity=quantity,
                    unit_price=unit_price,
                    amount=round(quantity * unit_price, 2),
                )
            )
        return tuple(items)

    def _date(self, value: date, style: int) -> str:
        if style == 0:
            return value.isoformat()
        if style == 1:
            return f"{value.day} {value.strftime('%B')} {value.year}"
        return f"{value.strftime('%B')} {value.day}, {value.year}"

    def _render(
        self,
        style: int,
        gold: InvoiceRecord,
        address: str,
        customer: str,
        symbol: str,
        tax_label: str,
        issue_text: str,
        due_text: str,
    ) -> str:
        if style == 0:
            return self._tabular(gold, address, customer, tax_label, issue_text, due_text)
        if style == 1:
            return self._leaders(gold, address, tax_label, issue_text, due_text)
        return self._compact(gold, symbol, tax_label, issue_text, due_text)

    def _tabular(
        self,
        gold: InvoiceRecord,
        address: str,
        customer: str,
        tax_label: str,
        issue_text: str,
        due_text: str,
    ) -> str:
        rows = "\n".join(
            f"{item.description:<42}{item.quantity:>5.0f}{self._grouped(item.unit_price):>14}"
            f"{self._grouped(item.amount):>14}"
            for item in gold.line_items
        )
        return (
            f"{gold.supplier.upper()}\n"
            f"{address}\n\n"
            "INVOICE\n\n"
            f"Invoice number: {gold.invoice_number}\n"
            f"Issue date: {issue_text}\n"
            f"Due date: {due_text}\n"
            f"Bill to: {customer}\n\n"
            f"{'Description':<42}{'Qty':>5}{'Unit price':>14}{'Amount':>14}\n"
            f"{rows}\n\n"
            f"{'Subtotal:':>52} {self._grouped(gold.subtotal):>14}\n"
            f"{tax_label + ':':>52} {self._grouped(gold.tax):>14}\n"
            f"{'Total (' + gold.currency + '):':>52} {self._grouped(gold.total):>14}\n\n"
            "Payment terms: net 30 days. Please quote the invoice number on payment."
        )

    def _leaders(
        self,
        gold: InvoiceRecord,
        address: str,
        tax_label: str,
        issue_text: str,
        due_text: str,
    ) -> str:
        rows = "\n".join(
            f"  {item.description:<40}{item.quantity:>4.0f}{self._plain(item.unit_price):>12}"
            f"{self._plain(item.amount):>14}"
            for item in gold.line_items
        )
        return (
            f"{gold.supplier}\n"
            f"{address}\n\n"
            f"INVOICE\n\n"
            f"Invoice no. {gold.invoice_number}\n"
            f"Issued: {issue_text}        Due: {due_text}\n"
            f"Supplier: {gold.supplier}\n"
            f"Currency: {gold.currency}\n\n"
            f"  {'Item':<40}{'Qty':>4}{'Price':>12}{'Line total':>14}\n"
            f"{rows}\n\n"
            f"  Subtotal {'.' * 28} {self._plain(gold.subtotal)}\n"
            f"  {tax_label} {'.' * (37 - len(tax_label))} {self._plain(gold.tax)}\n"
            f"  Amount due {'.' * 26} {self._plain(gold.total)}\n\n"
            "Remit within 30 days. Thank you for your business."
        )

    def _compact(
        self,
        gold: InvoiceRecord,
        symbol: str,
        tax_label: str,
        issue_text: str,
        due_text: str,
    ) -> str:
        rows = "\n".join(
            f"{item.quantity:.0f} x {item.description} @ {symbol}{self._grouped(item.unit_price)} "
            f"= {symbol}{self._grouped(item.amount)}"
            for item in gold.line_items
        )
        return (
            f"From: {gold.supplier}\n"
            f"Invoice {gold.invoice_number} issued {issue_text}, payment due {due_text}.\n"
            f"Currency: {gold.currency}.\n\n"
            f"{rows}\n\n"
            f"Subtotal: {symbol}{self._grouped(gold.subtotal)}\n"
            f"{tax_label}: {symbol}{self._grouped(gold.tax)}\n"
            f"Total due: {symbol}{self._grouped(gold.total)}"
        )

    def _plain(self, amount: float) -> str:
        return f"{amount:.2f}"

    def _grouped(self, amount: float) -> str:
        return f"{amount:,.2f}"
