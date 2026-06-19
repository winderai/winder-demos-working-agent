"""Command-line entry point: triage one invoice end-to-end.

    uv run invoice-triage --invoice data/samples/invoice_0001.txt

All defaults are defined here and passed as concrete values down the call chain.
"""

import argparse
import os
from pathlib import Path

from dotenv import load_dotenv

from invoice_agent.agent import agent_from_config
from invoice_agent.config import Config

DEFAULT_MODEL = "anthropic/claude-sonnet-4.6"
BASE_URL = "https://openrouter.ai/api/v1"
PROMPT_VERSION = "v1"


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Triage one invoice through the agent.")
    parser.add_argument(
        "--invoice",
        type=Path,
        default=Path("data/samples/invoice_0001.txt"),
        help="Path to the raw invoice text file.",
    )
    parser.add_argument(
        "--model",
        default=os.environ.get("OPENROUTER_MODEL", DEFAULT_MODEL),
        help="OpenRouter model slug used for extraction.",
    )
    parser.add_argument("--max-extract-attempts", type=int, default=3)
    parser.add_argument("--max-post-attempts", type=int, default=3)
    parser.add_argument(
        "--erp-failures",
        type=int,
        default=0,
        help="Force N transient ERP failures, to demonstrate the bounded-retry path.",
    )
    parser.add_argument("--cache-dir", type=Path, default=Path(".cache/extractions"))
    args = parser.parse_args()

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
        erp_failures_before_success=args.erp_failures,
    )
    agent = agent_from_config(config)
    result = agent.triage(args.invoice.read_text("utf-8"))
    print(result.summary())


if __name__ == "__main__":
    main()
