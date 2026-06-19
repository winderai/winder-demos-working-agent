"""The idempotency cache: identical inputs must not re-call the model, and the token
cost of a call is cached with its record so a replayed run reports the same cost."""

from pathlib import Path

from invoice_agent.cache import Cache, CachingExtractor
from invoice_agent.extraction import Extraction, FakeExtractor
from invoice_agent.invoice import InvoiceRecord
from invoice_agent.usage import Usage


class _ScriptedUsage:
    """A fake extractor that reports a fixed token usage, to test usage caching."""

    def __init__(self, record: InvoiceRecord, usage: Usage) -> None:
        self._record = record
        self._usage = usage
        self._calls = 0

    def extract(self, invoice_text: str, feedback: tuple[str, ...]) -> Extraction:
        self._calls += 1
        return Extraction(record=self._record, usage=self._usage)

    def call_count(self) -> int:
        return self._calls


def test_repeat_call_is_served_from_cache(clean_record: InvoiceRecord, tmp_path: Path) -> None:
    inner = FakeExtractor((clean_record,))
    extractor = CachingExtractor(inner, Cache(tmp_path), signature="model|v1")

    first = extractor.extract("invoice text", ())
    second = extractor.extract("invoice text", ())

    assert first.record == second.record
    assert inner.call_count() == 1  # the second call hit the cache, no re-bill


def test_different_feedback_is_a_different_key(clean_record: InvoiceRecord, tmp_path: Path) -> None:
    inner = FakeExtractor((clean_record, clean_record))
    extractor = CachingExtractor(inner, Cache(tmp_path), signature="model|v1")

    extractor.extract("invoice text", ())
    extractor.extract("invoice text", ("total: does not reconcile",))

    assert inner.call_count() == 2  # feedback changed, so the model is called again


def test_usage_is_cached_with_the_record(clean_record: InvoiceRecord, tmp_path: Path) -> None:
    inner = _ScriptedUsage(clean_record, Usage(input_tokens=11, output_tokens=7))
    extractor = CachingExtractor(inner, Cache(tmp_path), signature="model|v1")

    first = extractor.extract("invoice text", ())
    second = extractor.extract("invoice text", ())  # replayed from cache

    assert first.usage == Usage(input_tokens=11, output_tokens=7)
    assert second.usage == Usage(input_tokens=11, output_tokens=7)
    assert inner.call_count() == 1
