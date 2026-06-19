"""Content-addressed cache that makes re-running the agent free.

This is the idempotency mechanism required by CLAUDE.md: the only billed operation is
the extraction call, so ``CachingExtractor`` keys each call by its exact inputs (model
+ prompt version + invoice text + the validation feedback for this attempt) and stores
the result on disk. Re-running the same invoice replays every cached call and never
re-bills. Different feedback is a different key, so each self-correction attempt is
cached independently. The cached entry holds the record and the tokens the call cost,
so a replayed run reports the same cost it was first billed, never a misleading zero.
"""

import hashlib
import json
from pathlib import Path

from invoice_agent.extraction import Extraction, Extractor
from invoice_agent.invoice import InvoiceRecord
from invoice_agent.usage import Usage


class Cache:
    """A directory of JSON files keyed by a content hash."""

    def __init__(self, directory: Path) -> None:
        self._dir = directory

    def read(self, key: str) -> dict | None:
        path = self._dir / f"{key}.json"
        if not path.exists():
            return None
        return json.loads(path.read_text("utf-8"))

    def write(self, key: str, data: dict) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        path = self._dir / f"{key}.json"
        path.write_text(json.dumps(data, sort_keys=True, indent=2), "utf-8")


class CachingExtractor:
    """Wraps an :class:`Extractor`, serving cached results before calling the model."""

    def __init__(self, inner: Extractor, cache: Cache, signature: str) -> None:
        self._inner = inner
        self._cache = cache
        self._signature = signature

    def extract(self, invoice_text: str, feedback: tuple[str, ...]) -> Extraction:
        key = self._key(invoice_text, feedback)
        cached = self._cache.read(key)
        if cached is not None:
            return Extraction(
                record=InvoiceRecord.model_validate(cached["record"]),
                usage=Usage.from_dict(cached["usage"]),
            )
        extraction = self._inner.extract(invoice_text, feedback)
        self._cache.write(
            key, {"record": extraction.record.model_dump(), "usage": extraction.usage.as_dict()}
        )
        return extraction

    def _key(self, invoice_text: str, feedback: tuple[str, ...]) -> str:
        payload = json.dumps(
            {
                "signature": self._signature,
                "invoice_text": invoice_text,
                "feedback": list(feedback),
            },
            sort_keys=True,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()
