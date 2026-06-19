# Video walkthrough

An approximately 74-second terminal walkthrough of the invoice-triage agent running end to end: it
reads a raw invoice, extracts the structured record, validates the totals, posts to a mock
enterprise resource planning (ERP) webhook, and then demonstrates the bounded-retry path when the
webhook is forced to fail. The recording drives the real command-line interface (CLI). The
extraction step is served from the agent's content-addressed idempotency cache, so the capture
reproduces exactly and re-rendering it never re-bills; the cached record and the token counts shown
were produced by a real OpenRouter call, the same model and numbers committed to
[`evals/results.json`](../evals/results.json).

![Terminal walkthrough: the invoice-triage agent extracting, validating and posting an invoice, then retrying a forced ERP failure](walkthrough.gif)

Higher-quality version: [`walkthrough.mp4`](walkthrough.mp4).

## Transcript

The narration below mirrors the recording top to bottom. The comment lines and commands are what
appears on screen; the indented blocks are the agent's real output, quoted verbatim.

> This is an invoice-triage agent. It takes a single invoice as plain text, the kind an optical
> character recognition (OCR) step would hand over, extracts the structured fields a finance team
> needs, validates them against business rules, and posts the clean record to a mock enterprise
> resource planning (ERP) webhook. It is built on LangGraph as an explicit state graph: extract,
> then validate, then post, with a self-correcting loop back to extraction when validation fails and
> a bounded retry when the post fails. Each extraction is one call to Claude Sonnet 4.6 through
> OpenRouter at temperature zero.

On screen, then the raw invoice the agent ingests:

```
$ # Invoice triage: an agent extracts fields from an invoice, validates them, posts to an ERP
$ # Built on LangGraph: extract -> validate -> post, with self-correction and bounded retries
$ # One model call per extraction via OpenRouter (Claude Sonnet 4.6, temperature 0)
$ # The input is raw invoice text, the kind an OCR step hands over:
$ cat data/samples/invoice_0001.txt
ACME OFFICE SUPPLIES LTD
123 Industrial Estate, Leeds, LS1 4AB, United Kingdom
VAT reg: GB 123 4567 89

INVOICE

Invoice number: INV-2026-0001
Issue date: 4 May 2026
Due date: 3 June 2026
Bill to: Northgate Analytics Ltd

Description                                 Qty    Unit price    Amount
A4 printer paper, 80gsm (ream)               10         4.50      45.00
Black toner cartridge, model TN-2420          2        68.00     136.00
Ergonomic wired keyboard                      3        22.00      66.00

                                          Subtotal:               247.00
                                          VAT @ 20%:               49.40
                                          Total (GBP):            296.40

Payment terms: net 30 days. Please quote the invoice number on payment.
```

> Triaging it runs the graph end to end. The agent extracts the record, validation reconciles the
> subtotal plus value-added tax (VAT) against the total and confirms the required fields are present,
> and the record posts to the mock ERP, which returns a receipt. It posted in a single pass: one
> extraction attempt, one post attempt, a little over fifteen hundred tokens.

```
$ # Triage it: extract the record, validate the totals, post to the mock ERP
$ uv run invoice-triage --invoice data/samples/invoice_0001.txt
status: posted
extraction attempts: 1
post attempts: 1
tokens: 1210 in / 323 out
ERP receipt: ERP-INV-2026-0001 (accepted)
invoice: INV-2026-0001 GBP total=296.4
```

> Failure handling is part of the graph, not bolted on. Forcing two transient ERP outages makes the
> post fail twice; the bounded-retry edge sends the run back to the post node until it succeeds or
> the retry budget is spent. Here the post attempts climb from one to three and then succeed. The
> extraction is unchanged, so it is served from the idempotency cache and no second model call is
> made, which is why the token counts are identical to the first run.

```
$ # Failure handling is built in. Force two transient ERP outages to drive the bounded retry:
$ uv run invoice-triage --invoice data/samples/invoice_0001.txt --erp-failures 2
status: posted
extraction attempts: 1
post attempts: 3
tokens: 1210 in / 323 out
ERP receipt: ERP-INV-2026-0001 (accepted)
invoice: INV-2026-0001 GBP total=296.4
```

> The held-out evaluation backs the single run up: one hundred per cent field-level accuracy on
> twenty synthetic invoices, every record posted, at about eight tenths of a US cent per invoice.
> Those numbers, the seed and the model version are committed in `evals/results.json`.

```
$ # Post attempts climbed 1 -> 2 -> 3, then succeeded. Cached extraction, so no second model call
$ # Held-out eval: 100% field accuracy on 20 invoices, ~$0.008 each. See evals/results.json
```

## How it was recorded

The recording is scripted with [VHS](https://github.com/charmbracelet/vhs) from Charmbracelet, so it
reproduces deterministically. The source is [`walkthrough.tape`](walkthrough.tape). Warm the
extraction cache once (a single real OpenRouter call, a fraction of a US cent), then regenerate both
`walkthrough.gif` and `walkthrough.mp4`:

```bash
brew install vhs        # one-off; pulls ttyd, uses the system ffmpeg
uv run invoice-triage --invoice data/samples/invoice_0001.txt   # warms the cache with one real call
vhs docs/walkthrough.tape
```

Both on-screen runs read the same invoice, so the second run reuses the first run's cached
extraction: rendering the tape issues at most one model call on a cold checkout, and none at all
once the cache is warm. That is the same content-addressed cache the agent and the evaluation use,
so the walkthrough cannot drift from the committed numbers.

This is the reproducible terminal walkthrough that ships with the repo. A 60 to 90 second screen
recording with a human voiceover, hosted on Loom or Vimeo for the anchored winder.ai page, can be
produced separately using the narration above as its script.
