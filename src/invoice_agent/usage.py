"""Token usage of model calls, carried through the agent so a run can report cost.

``Usage`` is an immutable value object accumulated in the graph state: each extraction
call adds its tokens to the running total, so a finished triage knows exactly what it
cost. It is cached alongside each extraction (see :mod:`invoice_agent.cache`), so a
replayed run reports the same token total it cost when first billed, never re-billing.
Input and output tokens are kept apart because OpenRouter prices them separately.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Usage:
    """Input and output tokens spent by one or more model calls."""

    input_tokens: int
    output_tokens: int

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens

    def plus(self, other: "Usage") -> "Usage":
        """The combined usage of this and another call."""
        return Usage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
        )

    def as_dict(self) -> dict:
        return {"input_tokens": self.input_tokens, "output_tokens": self.output_tokens}

    @classmethod
    def from_dict(cls, data: dict) -> "Usage":
        return cls(input_tokens=data["input_tokens"], output_tokens=data["output_tokens"])
