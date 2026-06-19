"""The extraction step: turn raw invoice text into an :class:`InvoiceRecord`.

``LlmExtractor`` is the only place that talks to a model. It is bound to OpenRouter
through LangChain's OpenAI-compatible client (transport only, not a second provider)
and uses structured output so the model must return the exact schema. On a retry it
is handed the previous validation errors so it can repair its own mistake. Every call
returns an :class:`Extraction`, the record paired with the tokens the call cost, so a
triage run can report its own cost without a second accounting pass.

``FakeExtractor`` returns a scripted sequence of records with no network or model
call, so the graph, validation loop and retry logic can be tested deterministically.
"""

from dataclasses import dataclass
from typing import Protocol

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from invoice_agent.invoice import InvoiceRecord
from invoice_agent.usage import Usage

_SYSTEM_PROMPT = (
    "You are the extraction step of an automated invoice-triage agent in a finance "
    "pipeline. Read the raw invoice text and return the structured fields exactly as "
    "they appear. Rules: dates must be ISO 8601 (YYYY-MM-DD); currency must be the "
    "ISO 4217 code (GBP, USD, EUR, ...); numbers must be plain numerics with no "
    "currency symbols or thousands separators; list every billed line with its own "
    "amount. Do not invent values that are not present in the text."
)


@dataclass(frozen=True)
class Extraction:
    """A model's extracted record paired with the tokens the call cost."""

    record: InvoiceRecord
    usage: Usage


class Extractor(Protocol):
    """Turns invoice text (plus any prior validation feedback) into an extraction."""

    def extract(self, invoice_text: str, feedback: tuple[str, ...]) -> Extraction: ...


class LlmExtractor:
    """Extracts via an OpenRouter-backed chat model using structured output."""

    def __init__(self, model: str, api_key: str, base_url: str) -> None:
        chat = ChatOpenAI(
            model=model,
            api_key=api_key,
            base_url=base_url,
            temperature=0,
            max_retries=2,
            default_headers={"X-Title": "winder-demos-working-agent"},
        )
        self._structured = chat.with_structured_output(
            InvoiceRecord, method="function_calling", include_raw=True
        )

    def extract(self, invoice_text: str, feedback: tuple[str, ...]) -> Extraction:
        messages = [
            SystemMessage(_SYSTEM_PROMPT),
            HumanMessage(self._user_prompt(invoice_text, feedback)),
        ]
        result = self._structured.invoke(messages)
        return Extraction(record=result["parsed"], usage=self._usage(result["raw"]))

    def _usage(self, raw: object) -> Usage:
        meta = getattr(raw, "usage_metadata", None) or {}
        return Usage(
            input_tokens=int(meta.get("input_tokens", 0)),
            output_tokens=int(meta.get("output_tokens", 0)),
        )

    def _user_prompt(self, invoice_text: str, feedback: tuple[str, ...]) -> str:
        if not feedback:
            return f"Invoice text:\n\n{invoice_text}"
        problems = "\n".join(f"- {line}" for line in feedback)
        return (
            f"Invoice text:\n\n{invoice_text}\n\n"
            "Your previous extraction failed these validation checks. Re-read the "
            f"invoice and correct them:\n{problems}"
        )


class FakeExtractor:
    """Returns a scripted sequence of records; the last one repeats once exhausted.

    The fake spends no tokens, so every extraction reports ``Usage(0, 0)``.
    """

    def __init__(self, records: tuple[InvoiceRecord, ...]) -> None:
        self._records = records
        self._calls = 0

    def extract(self, invoice_text: str, feedback: tuple[str, ...]) -> Extraction:
        record = self._records[min(self._calls, len(self._records) - 1)]
        self._calls += 1
        return Extraction(record=record, usage=Usage(input_tokens=0, output_tokens=0))

    def call_count(self) -> int:
        return self._calls
