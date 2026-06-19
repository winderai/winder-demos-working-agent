"""The LangGraph state graph that wires the triage loop together.

The graph has three nodes (extract, validate, post) over one typed state object.
Conditional edges encode the control policy:

    START -> extract -> validate --(clean)------------> post --(accepted)--> END
                           |  ^                            |  ^
              (errors, budget left) repair          (failed, budget left) retry
                           |  |                            |  |
                           +--+ re-extract                 +--+ re-post
                           |                               |
              (errors, budget spent) ----> END   (failed, budget spent) ----> END

Routing is deterministic (driven by validation outcomes and retry budgets, not by a
model deciding its own control flow), which keeps runs reproducible. The model's job
is extraction and self-correction; validation and posting are the agent's tools.
"""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from invoice_agent.erp import Erp, ErpUnavailable, Receipt
from invoice_agent.extraction import Extractor
from invoice_agent.invoice import InvoiceRecord
from invoice_agent.rules import Rules
from invoice_agent.usage import Usage


class TriageState(TypedDict):
    """The single typed state object that flows through every node."""

    invoice_text: str
    record: InvoiceRecord | None
    errors: tuple[str, ...]
    attempts: int
    post_attempts: int
    receipt: Receipt | None
    usage: Usage


def initial_state(invoice_text: str) -> TriageState:
    return TriageState(
        invoice_text=invoice_text,
        record=None,
        errors=(),
        attempts=0,
        post_attempts=0,
        receipt=None,
        usage=Usage(input_tokens=0, output_tokens=0),
    )


def build_agent_graph(
    extractor: Extractor,
    rules: Rules,
    erp: Erp,
    max_extract_attempts: int,
    max_post_attempts: int,
):
    """Compile the triage graph over the given tools and retry budgets."""

    def extract(state: TriageState) -> dict:
        extraction = extractor.extract(state["invoice_text"], state["errors"])
        return {
            "record": extraction.record,
            "attempts": state["attempts"] + 1,
            "usage": state["usage"].plus(extraction.usage),
        }

    def validate(state: TriageState) -> dict:
        problems = rules.check(state["record"])
        return {"errors": tuple(problem.describe() for problem in problems)}

    def post(state: TriageState) -> dict:
        attempts = state["post_attempts"] + 1
        try:
            receipt = erp.post(state["record"])
            return {"receipt": receipt, "post_attempts": attempts}
        except ErpUnavailable:
            return {"receipt": None, "post_attempts": attempts}

    def after_validate(state: TriageState) -> str:
        if not state["errors"]:
            return "post"
        if state["attempts"] < max_extract_attempts:
            return "extract"
        return END

    def after_post(state: TriageState) -> str:
        if state["receipt"] is not None:
            return END
        if state["post_attempts"] < max_post_attempts:
            return "post"
        return END

    builder = StateGraph(TriageState)
    builder.add_node("extract", extract)
    builder.add_node("validate", validate)
    builder.add_node("post", post)
    builder.add_edge(START, "extract")
    builder.add_edge("extract", "validate")
    builder.add_conditional_edges(
        "validate", after_validate, {"post": "post", "extract": "extract", END: END}
    )
    builder.add_conditional_edges("post", after_post, {"post": "post", END: END})
    return builder.compile()
