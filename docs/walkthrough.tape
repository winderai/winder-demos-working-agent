# walkthrough.tape: VHS script for the invoice-triage agent terminal walkthrough.
#
# Renders docs/walkthrough.gif (embedded in the README) and docs/walkthrough.mp4.
# It drives the real command-line interface. The extraction step is served from the
# agent's idempotency cache, so the capture reproduces deterministically and
# re-rendering never re-bills; the cached record and its token counts come from a
# real OpenRouter call (the same model and numbers as evals/results.json).
#
# Prerequisites before rendering:
#   - OPENROUTER_API_KEY set in .env (only used to warm the cache on a cold checkout)
#   - cache warmed once:  uv run invoice-triage --invoice data/samples/invoice_0001.txt
#   - vhs installed (brew install vhs)
# Render with:  vhs docs/walkthrough.tape

Output docs/walkthrough.gif
Output docs/walkthrough.mp4

Require uv

Set Shell "bash"
Set FontSize 15
Set Width 1200
Set Height 760
Set Padding 24
Set TypingSpeed 40ms
Set Framerate 24

# Setup (hidden from the recording): clean prompt, known directory, clear screen.
Hide
Type "export PATH=/opt/homebrew/bin:$PATH" Enter
Type "cd /Users/phil/code/winderai/winder-demos-working-agent" Enter
Type "export PS1='$ '" Enter
Type "clear" Enter
Show

Sleep 1s
Type "# Invoice triage: an agent extracts fields from an invoice, validates them, posts to an ERP" Sleep 400ms Enter
Sleep 700ms
Type "# Built on LangGraph: extract -> validate -> post, with self-correction and bounded retries" Sleep 400ms Enter
Sleep 700ms
Type "# One model call per extraction via OpenRouter (Claude Sonnet 4.6, temperature 0)" Sleep 400ms Enter
Sleep 1500ms

Type "# The input is raw invoice text, the kind an OCR step hands over:" Sleep 400ms Enter
Sleep 500ms
Type "cat data/samples/invoice_0001.txt" Enter
Sleep 4s

Type "# Triage it: extract the record, validate the totals, post to the mock ERP" Sleep 400ms Enter
Sleep 700ms
Type "uv run invoice-triage --invoice data/samples/invoice_0001.txt" Enter
Sleep 7s

Type "# Posted in one pass. Validation reconciled subtotal + tax = total; the ERP returned a receipt" Sleep 400ms Enter
Sleep 3s

Type "# Failure handling is built in. Force two transient ERP outages to drive the bounded retry:" Sleep 400ms Enter
Sleep 700ms
Type "uv run invoice-triage --invoice data/samples/invoice_0001.txt --erp-failures 2" Enter
Sleep 5s

Type "# Post attempts climbed 1 -> 2 -> 3, then succeeded. Cached extraction, so no second model call" Sleep 400ms Enter
Sleep 3s

Type "# Held-out eval: 100% field accuracy on 20 invoices, ~$0.008 each. See evals/results.json" Sleep 400ms Enter
Sleep 4s
