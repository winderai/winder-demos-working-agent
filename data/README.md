# Data

The agent runs on **synthetic invoices**. Synthetic data is the right corpus here for
three reasons set out in the main README's decision log (D1):

- **Exact ground truth.** Each invoice is generated from known field values, so
  field-level extraction accuracy can be scored by direct comparison, with no LLM judge.
- **Fully public, no PII, no licensing.** Real invoices carry supplier and customer
  details we cannot publish; synthetic ones carry none. This satisfies the
  public-datasets-only constraint in `CLAUDE.md`.
- **Reproducible.** Generated from a fixed seed, the set regenerates identically, which
  satisfies the deterministic-where-possible constraint.

## What is here now

`samples/` holds two hand-written example invoices used by the demo run and the
walkthrough. They are deliberately messy in layout (different vendors, currencies and
date formats) but arithmetically clean, so they exercise the happy path end-to-end:

```bash
uv run invoice-triage --invoice data/samples/invoice_0001.txt
```

## The held-out evaluation set

The labelled held-out set is generated, not stored. `src/invoice_agent/synthetic.py`
(`SyntheticInvoices`) renders invoices from known field values, so each one comes with
its exact gold `InvoiceRecord`. The corpus is a pure function of `(seed, count)`: the
same seed regenerates byte-identical text and gold, so there is nothing to commit and
nothing to drift. The published run uses seed 7, count 20.

The invoices are deliberately varied. They differ in layout (three templates), currency
(GBP, USD, EUR), date wording (ISO, `4 May 2026`, `May 4, 2026`) and number formatting
(thousands separators, currency symbols), because normalising that mess into clean ISO
fields is the extraction work the agent exists to do. Every gold record reconciles under
the business rules by construction (a test asserts this), so the set never penalises the
agent for the generator's own arithmetic.

Scoring is exact and judge-free (`src/invoice_agent/scoring.py`): each extracted field is
compared directly against gold (money within a penny, supplier case-insensitive). Run it
and reproduce the published numbers with:

```bash
uv run python evals/run.py
```

The run is idempotent: the agent's extraction cache means a re-run never re-bills, and
`evals/results.json` is only recomputed when the seed, count, model or code version
changes (or you pass `--force`). The committed numbers and per-invoice cost live in
`evals/results.json`.
