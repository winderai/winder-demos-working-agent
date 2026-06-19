"""The synthetic corpus: reproducible, valid by construction, and varied."""

from invoice_agent.rules import Rules
from invoice_agent.synthetic import SyntheticInvoices


def test_same_seed_regenerates_identically() -> None:
    first = SyntheticInvoices(7, 6).all()
    second = SyntheticInvoices(7, 6).all()
    assert [sample.text for sample in first] == [sample.text for sample in second]
    assert [sample.gold for sample in first] == [sample.gold for sample in second]


def test_count_is_respected() -> None:
    assert len(SyntheticInvoices(7, 12).all()) == 12


def test_every_gold_record_reconciles_under_the_rules() -> None:
    rules = Rules()
    for sample in SyntheticInvoices(7, 20).all():
        assert rules.check(sample.gold) == (), sample.gold.invoice_number


def test_gold_is_canonical_and_present_in_the_text() -> None:
    for sample in SyntheticInvoices(3, 15).all():
        gold = sample.gold
        assert len(gold.currency) == 3 and gold.currency.isalpha()
        assert gold.line_items
        assert gold.invoice_number in sample.text


def test_invoices_are_not_all_alike() -> None:
    texts = [sample.text for sample in SyntheticInvoices(7, 8).all()]
    assert len(set(texts)) == len(texts)
