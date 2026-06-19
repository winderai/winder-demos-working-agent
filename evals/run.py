"""Run the held-out evaluation and write evals/results.json.

    uv run python evals/run.py

The harness generates a seeded synthetic invoice corpus (known gold for every field),
runs the real agent over it, and scores field-level extraction accuracy by direct
comparison. Secondary metrics fall out for free: how often a post succeeded, how often
self-correction fired, and the mean token cost per invoice.

Idempotent on two levels. If results.json already records a run with the same signature
(seed, count, model, prompt and code versions), this prints the stored summary and exits
without calling the model. Even a forced re-run replays the agent's extraction cache, so
billed calls happen at most once per (invoice, attempt). Pass --force to recompute.

A full cold run calls the model once per invoice, more when self-correction fires. At the
published seed and count that is well under a dollar on Claude Sonnet; the exact token and
USD figures (priced from OpenRouter's live model list) land in results.json.
"""

import argparse
import hashlib
import json
import os
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

from invoice_agent.agent import Agent, agent_from_config
from invoice_agent.config import Config
from invoice_agent.scoring import Comparison
from invoice_agent.synthetic import Sample, SyntheticInvoices

DEFAULT_MODEL = "anthropic/claude-sonnet-4.6"
BASE_URL = "https://openrouter.ai/api/v1"
MODELS_URL = "https://openrouter.ai/api/v1/models"
PROMPT_VERSION = "v1"
GENERATOR_VERSION = "v1"
SCORING_VERSION = "v1"
DEFAULT_SEED = 7
DEFAULT_COUNT = 20


def main() -> None:
    load_dotenv()
    args = _parse_args()
    out = args.out
    signature = _signature(args)

    if out.exists() and not args.force:
        existing = json.loads(out.read_text("utf-8"))
        if existing.get("run", {}).get("signature") == signature:
            print(f"{out} already holds this run (signature {signature[:12]}); nothing to do.")
            print(_summary(existing))
            return

    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        raise SystemExit("OPENROUTER_API_KEY is not set. Copy .env.example to .env and add it.")

    config = Config(
        api_key=api_key,
        model=args.model,
        base_url=BASE_URL,
        max_extract_attempts=args.max_extract_attempts,
        max_post_attempts=args.max_post_attempts,
        cache_dir=args.cache_dir,
        prompt_version=PROMPT_VERSION,
        erp_failures_before_success=0,
    )
    agent = agent_from_config(config)
    samples = SyntheticInvoices(args.seed, args.count).all()
    per_invoice = [_score_one(agent, sample, index) for index, sample in enumerate(samples)]

    pricing = _pricing(args.model, api_key)
    results = {
        "run": {
            "date": date.today().isoformat(),
            "seed": args.seed,
            "count": args.count,
            "model": args.model,
            "prompt_version": PROMPT_VERSION,
            "generator_version": GENERATOR_VERSION,
            "scoring_version": SCORING_VERSION,
            "max_extract_attempts": args.max_extract_attempts,
            "max_post_attempts": args.max_post_attempts,
            "signature": signature,
        },
        "metrics": _aggregate(per_invoice, pricing),
        "per_invoice": per_invoice,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2) + "\n", "utf-8")
    print(f"Wrote {out}")
    print(_summary(results))


def _score_one(agent: Agent, sample: Sample, index: int) -> dict:
    result = agent.triage(sample.text)
    card = Comparison(result.record, sample.gold).score()
    print(
        f"[{index + 1:>3}] {sample.gold.invoice_number:<14} {result.status:<17} "
        f"fields {card.fields_correct}/{card.fields_total} "
        f"attempts {result.attempts} tokens {result.usage.total_tokens}"
    )
    return {
        "invoice_number": sample.gold.invoice_number,
        "status": result.status,
        "attempts": result.attempts,
        "post_attempts": result.post_attempts,
        "header_correct": card.header_correct,
        "header_total": card.header_total,
        "line_correct": card.line_correct,
        "line_total": card.line_total,
        "is_exact": card.is_exact,
        "input_tokens": result.usage.input_tokens,
        "output_tokens": result.usage.output_tokens,
    }


def _aggregate(rows: list[dict], pricing: tuple[float, float] | None) -> dict:
    count = len(rows)
    header_correct = sum(row["header_correct"] for row in rows)
    header_total = sum(row["header_total"] for row in rows)
    line_correct = sum(row["line_correct"] for row in rows)
    line_total = sum(row["line_total"] for row in rows)
    fields_correct = header_correct + line_correct
    fields_total = header_total + line_total
    input_tokens = sum(row["input_tokens"] for row in rows)
    output_tokens = sum(row["output_tokens"] for row in rows)
    metrics = {
        "header_field_accuracy": _ratio(header_correct, header_total),
        "line_item_accuracy": _ratio(line_correct, line_total),
        "overall_field_accuracy": _ratio(fields_correct, fields_total),
        "exact_invoice_match_rate": _ratio(sum(row["is_exact"] for row in rows), count),
        "post_success_rate": _ratio(sum(row["status"] == "posted" for row in rows), count),
        "self_correction_rate": _ratio(sum(row["attempts"] > 1 for row in rows), count),
        "mean_extract_attempts": _ratio(sum(row["attempts"] for row in rows), count),
        "tokens": {
            "mean_input": round(input_tokens / count) if count else 0,
            "mean_output": round(output_tokens / count) if count else 0,
            "mean_total": round((input_tokens + output_tokens) / count) if count else 0,
            "total": input_tokens + output_tokens,
        },
    }
    metrics["cost_usd"] = _cost(input_tokens, output_tokens, count, pricing)
    return metrics


def _cost(
    input_tokens: int, output_tokens: int, count: int, pricing: tuple[float, float] | None
) -> dict | None:
    if pricing is None:
        return None
    input_price, output_price = pricing
    total = input_tokens * input_price + output_tokens * output_price
    return {
        "per_invoice_mean": round(total / count, 6) if count else 0,
        "total": round(total, 6),
        "input_price_per_token": input_price,
        "output_price_per_token": output_price,
        "pricing_source": f"OpenRouter /models, fetched {date.today().isoformat()}",
    }


def _pricing(model: str, api_key: str) -> tuple[float, float] | None:
    request = urllib.request.Request(MODELS_URL, headers={"Authorization": f"Bearer {api_key}"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None
    for entry in payload.get("data", []):
        if entry.get("id") == model:
            pricing = entry.get("pricing", {})
            try:
                return float(pricing["prompt"]), float(pricing["completion"])
            except (KeyError, TypeError, ValueError):
                return None
    return None


def _ratio(numerator: float, denominator: int) -> float:
    return round(numerator / denominator, 4) if denominator else 0.0


def _signature(args: argparse.Namespace) -> str:
    payload = json.dumps(
        {
            "seed": args.seed,
            "count": args.count,
            "model": args.model,
            "prompt_version": PROMPT_VERSION,
            "generator_version": GENERATOR_VERSION,
            "scoring_version": SCORING_VERSION,
            "max_extract_attempts": args.max_extract_attempts,
            "max_post_attempts": args.max_post_attempts,
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _summary(results: dict) -> str:
    metrics = results["metrics"]
    run = results["run"]
    lines = [
        f"seed {run['seed']}  count {run['count']}  model {run['model']}",
        f"header field accuracy : {metrics['header_field_accuracy']}",
        f"line item accuracy    : {metrics['line_item_accuracy']}",
        f"overall field accuracy: {metrics['overall_field_accuracy']}",
        f"exact invoice match   : {metrics['exact_invoice_match_rate']}",
        f"post success rate     : {metrics['post_success_rate']}",
        f"self-correction rate  : {metrics['self_correction_rate']}",
        f"mean tokens / invoice : {metrics['tokens']['mean_total']}",
    ]
    cost = metrics.get("cost_usd")
    if cost is not None:
        lines.append(f"mean cost / invoice   : ${cost['per_invoice_mean']}")
    return "\n".join(lines)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the held-out invoice-triage evaluation.")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--count", type=int, default=DEFAULT_COUNT)
    parser.add_argument(
        "--model",
        default=os.environ.get("OPENROUTER_MODEL", DEFAULT_MODEL),
        help="OpenRouter model slug used for extraction.",
    )
    parser.add_argument("--max-extract-attempts", type=int, default=3)
    parser.add_argument("--max-post-attempts", type=int, default=3)
    parser.add_argument("--cache-dir", type=Path, default=Path(".cache/extractions"))
    parser.add_argument("--out", type=Path, default=Path("evals/results.json"))
    parser.add_argument(
        "--force",
        action="store_true",
        help="Recompute even if results.json already records this signature.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    main()
