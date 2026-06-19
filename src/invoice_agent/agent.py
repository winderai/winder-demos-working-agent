"""The agent facade and the result it returns.

``Agent`` hides the compiled graph behind one method, ``triage``. ``agent_from_config``
is the factory that wires the real implementations (an OpenRouter-backed extractor with
the idempotency cache, the business rules, the mock ERP) from a :class:`Config`.
"""

from dataclasses import dataclass

from invoice_agent.cache import Cache, CachingExtractor
from invoice_agent.config import Config
from invoice_agent.erp import Erp, MockErp, Receipt
from invoice_agent.extraction import Extractor, LlmExtractor
from invoice_agent.graph import build_agent_graph, initial_state
from invoice_agent.invoice import InvoiceRecord
from invoice_agent.rules import Rules
from invoice_agent.usage import Usage


@dataclass(frozen=True)
class TriageResult:
    """The outcome of one triage run, ready to print or assert against."""

    record: InvoiceRecord | None
    status: str
    errors: tuple[str, ...]
    receipt: Receipt | None
    attempts: int
    post_attempts: int
    usage: Usage

    @classmethod
    def from_state(cls, state: dict) -> "TriageResult":
        receipt = state["receipt"]
        errors = state["errors"]
        if receipt is not None:
            status = "posted"
        elif errors:
            status = "failed_validation"
        else:
            status = "failed_post"
        return cls(
            record=state["record"],
            status=status,
            errors=errors,
            receipt=receipt,
            attempts=state["attempts"],
            post_attempts=state["post_attempts"],
            usage=state["usage"],
        )

    def summary(self) -> str:
        lines = [
            f"status: {self.status}",
            f"extraction attempts: {self.attempts}",
            f"post attempts: {self.post_attempts}",
            f"tokens: {self.usage.input_tokens} in / {self.usage.output_tokens} out",
        ]
        if self.receipt is not None:
            lines.append(f"ERP receipt: {self.receipt.erp_id} ({self.receipt.status})")
        if self.errors:
            lines.append("outstanding validation errors:")
            lines.extend(f"  - {error}" for error in self.errors)
        if self.record is not None:
            lines.append(
                f"invoice: {self.record.invoice_number} "
                f"{self.record.currency} total={self.record.total}"
            )
        return "\n".join(lines)


class Agent:
    """Runs one invoice through the compiled triage graph."""

    def __init__(self, graph) -> None:
        self._graph = graph

    @classmethod
    def from_parts(
        cls,
        extractor: Extractor,
        rules: Rules,
        erp: Erp,
        max_extract_attempts: int,
        max_post_attempts: int,
    ) -> "Agent":
        graph = build_agent_graph(extractor, rules, erp, max_extract_attempts, max_post_attempts)
        return cls(graph)

    def triage(self, invoice_text: str) -> TriageResult:
        final = self._graph.invoke(initial_state(invoice_text))
        return TriageResult.from_state(final)


def agent_from_config(config: Config) -> Agent:
    extractor = CachingExtractor(
        LlmExtractor(config.model, config.api_key, config.base_url),
        Cache(config.cache_dir),
        signature=f"{config.model}|{config.prompt_version}",
    )
    return Agent.from_parts(
        extractor,
        Rules(),
        MockErp(failures_before_success=config.erp_failures_before_success),
        config.max_extract_attempts,
        config.max_post_attempts,
    )
