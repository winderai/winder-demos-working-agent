# CLAUDE.md — winder.ai demo repo

Drop this file (renamed to `CLAUDE.md`) at the root of every new `winder-demos-*` GitHub repository. It tells Claude / coding agents the standards every demo repo shares, so all demos have the same shape, README, and editorial voice.

## Repo purpose

This repository is **one demo** for [winder.ai](https://winder.ai). Each demo anchors a specific page on the main site as the non-substitutable proof asset (the "show, don't tell" artefact). The demo exists so a visitor to the anchored page can:

1. **Read the README** to understand the architecture and see real benchmark numbers
2. **Watch the embedded video walkthrough** to see the system actually running
3. **Clone the repo and run it themselves** against their own API keys

Marketing screenshots and vague "we use cutting-edge AI" claims do not count. Working code and real numbers do.

## The anchored page

Every repo's README links back to a specific winder.ai page. Set this in the README front-matter section. Example: `Anchors: https://winder.ai/services/llm-consulting-development/`.

## Hard constraints

- **No live LLM endpoints hosted by us.** Visitors run the code locally with their own API keys. We never serve LLM tokens. Zero ongoing infrastructure cost on our side.
- **Single provider, single key — OpenRouter.** All LLM / embedding / reranker calls go through OpenRouter via one `OPENROUTER_API_KEY`. Don't introduce a second provider. Don't pin to Anthropic / OpenAI / Voyage SDKs directly. The first demo that tried multi-provider burned ~24 of 45 iterations on credential blockers (see `RETROSPECTIVE.md` in `winder-demos-rag-explainer`).
- **Eval numbers are real, run once, baked into the README.** No "results may vary" placeholders. If the demo includes evals (RAGAS, DeepEval, held-out accuracy, drift detection lag), the numbers in the README came from a real run on a named dataset. Include the run date.
- **Public datasets only.** Never index client data, even sanitised. Use a named public corpus (ArXiv, UK government white papers, Lending Club, public ACORD samples, etc.) and explain in the README why it's relevant.
- **Deterministic where possible.** Pin model versions, set seeds, document non-determinism. Visitors who clone and run should get numbers within a small delta of ours.
- **One demo per repo.** Don't conflate demos. If a second use-case needs showing, start a second repo.
- **Idempotent expensive operations.** Any long-running or paid step (ingest, embedding, eval runs) must check "already done?" before doing work. Re-running the demo end-to-end must not re-embed an indexed corpus or re-run an already-scored eval. Bake idempotency in from day one — retrofitting it cost the first demo ~14 wasted iterations of duplicated ingest.

## Required repo layout

```
.
├── CLAUDE.md              (this file — kept for future agents)
├── README.md              (the main artefact — see structure below)
├── LICENSE                (MIT)
├── pyproject.toml         (or package.json — language as appropriate)
├── .gitignore
├── src/                   (runnable code)
├── data/
│   └── README.md          (links to the named public corpus + download script)
├── evals/
│   ├── run.py             (or equivalent — reproduces the published numbers)
│   └── results.json       (the published numbers, committed)
├── docs/
│   ├── architecture.png   (the diagram from the README)
│   └── video.md           (link + transcript of the walkthrough video)
└── .github/
    └── workflows/         (lint + tests only — NEVER run paid LLM calls in CI)
```

## Required README structure

Every demo README has these sections in this order:

```markdown
# <Demo title>

> A working demo from [winder.ai](https://winder.ai) anchoring
> [<anchored page title>](<anchored URL>).

## What this shows
One paragraph (3-5 sentences). Plain language. What problem does the
demo solve, what techniques does it use, and what makes it non-obvious.

## Results (run <DATE>)
A table with real numbers. Eval metric, dataset, score, model version,
seed. No placeholders. Example:

| Metric              | Dataset                 | Score | Model            | Seed |
|---------------------|-------------------------|-------|------------------|------|
| Faithfulness (RAGAS)| ArXiv ML 2026-Q1 (500q) | 0.87  | Claude 4.6 Sonnet| 42   |

## Architecture
Embed `docs/architecture.png`. One paragraph below explaining the
moving parts and the design decisions (why this vector DB, why this
chunking strategy, etc.).

## Video walkthrough
Embed or link the 60-90s walkthrough video. Transcript in `docs/video.md`.

## Run it yourself
Step-by-step. Visitor uses their own API keys.

```bash
git clone https://github.com/winderai/winder-demos-<name>
cd winder-demos-<name>
cp .env.example .env  # add your API keys
uv sync               # or npm install
uv run python -m demo.run
```

## Reproduce our evals
```bash
uv run python evals/run.py
```
Note: a single eval run on the published dataset costs approximately $X
in LLM tokens. CI does not run paid evals.

## Want help with this in production?
[winder.ai](https://winder.ai) builds, evaluates, and ships systems like
this for [UK and US clients](<anchored URL>). Get in touch:
hello@winder.ai.
```

## Code standards

- **Language**: Python by default unless the demo's natural ecosystem is JS/TS (e.g. an interactive frontend). Justify any other choice in the README.
- **Python project**: use `uv` for dependency management. `pyproject.toml`, not `requirements.txt`. Pin all LLM SDK versions exactly.
- **Style**: ruff format + ruff check. Type hints required on public functions.
- **Tests**: enough to confirm the pipeline runs end-to-end on a tiny sample. Real eval lives in `evals/`, not in tests, and is run manually.
- **Secrets**: never commit API keys. `.env.example` shows the variables needed; `.env` is gitignored.
- **Dependencies**: pin the LLM provider SDK (Anthropic, OpenAI, etc.) to a specific minor version so reproducibility is real.

## Cost discipline

- Eval runs cost money. Run them once, commit the results, don't re-run on every change.
- CI runs lint + tests only. **Never run paid LLM calls in CI.**
- Document the per-run cost of evals in the README. Visitors should know what they're committing before they `uv run python evals/run.py`.

## Editorial standards

These carry over from the main winder.ai repo (`CLAUDE.md` in the parent project):

- **British English** throughout (optimise, organisation, behaviour, colour).
- **No em-dashes.** Use commas, colons, parentheses, or split sentences.
- **No hype words**: avoid "revolutionary", "game-changing", "cutting-edge", "leverage", "synergy", "transform", "unleash".
- **Paragraphs**: max 4-5 lines.
- **Tone**: professional, informative, opinionated. Explain trade-offs.
- **Acronyms expanded on first use** (RAG, LLM, MLOps, IDP).

## Architecture diagram

Every demo has one diagram at `docs/architecture.png`. Options:

- **Excalidraw** (preferred — hand-drawn feel matches the editorial voice; use the `excalidraw-diagram` skill in the main repo if you have access)
- **Mermaid** (rendered to PNG; commit the `.mmd` source alongside)
- **Hand-drawn / Figma** export

The diagram shows the data flow end-to-end: input → preprocessing → model(s) → output → eval. Annotated. Not a marketing wireframe.

## Video walkthrough

- Length: 60-90 seconds. Longer is fine if the demo genuinely warrants it; under 60s is usually too thin.
- Content: screen recording of the system running on a real input, showing real output. Voiceover narrating what's happening. No slides, no marketing intro.
- Host: Loom or Vimeo. Avoid YouTube (autoplay-next pulls visitors away).
- Transcript: commit in `docs/video.md` for accessibility and SEO indexability.

## License

MIT. The whole point is visitors clone and use it. Permissive licence removes friction.

## Cross-linking back to winder.ai

The README must:
- Open with a one-line quote linking to winder.ai
- Link to the anchored page in the "What this shows" section
- Close with a "want help with this in production?" CTA linking to winder.ai contact

The main winder.ai page anchoring this demo must:
- Link to the demo repo from the page body (not just the footer)
- Embed the video walkthrough
- Cite the eval numbers (with a "Source: <repo>/evals/results.json" attribution line)

## Run-loop discipline (when building this demo via `pummel.sh`)

Demos are built by an autonomous loop: `pummel.sh` runs `claude -p prompt.md` once per iteration as a fresh one-shot process. Three iron rules from the first demo's retrospective:

1. **Mark outward-facing tasks HUMAN-ONLY in the README** and exclude them from the loop. The final winder.ai PR (embedding the demo in the live anchored page) is always HUMAN-ONLY. The loop will never have authority to push public artefacts or open PRs against winder.ai.
2. **Loop sentinels** (the agent writes these as exact lines to `PROGRESS.md`; `pummel.sh` watches for them):
   - `ALL_TASKS_COMPLETE` — every loop-eligible task is done; loop exits cleanly
   - `NEEDS_HUMAN: <one-line reason>` — the agent is blocked (missing credential, ambiguous scope, outward-facing step, scope conflict it can't resolve). Loop pauses; human resolves; human removes the sentinel line to resume
3. **Never detach a long job at end-of-turn.** A one-shot `claude -p` process exits when the turn ends, taking any background notification channel with it. Either run long operations synchronously inside the iteration, or make them resumable via the idempotency rule above. Don't `nohup` or `&` and wait — the next iteration won't see the notification.

These rules live in `prompt.md` and `pummel.sh` in each demo repo. Don't weaken them.

## When starting a new demo

1. Create a new public repo: `github.com/winderai/winder-demos-<demo-slug>`
2. Copy this `CLAUDE.md` in unchanged
3. Set the `Anchors:` URL at the top of the README to the winder.ai page this demo supports
4. Add the `OPENROUTER_API_KEY` to `.env` BEFORE the first `pummel.sh` run. Don't let the loop discover this is missing.
5. Mark the final "open a PR on winder.ai" step in the README explicitly HUMAN-ONLY
6. Follow the layout and README structure above
7. When ready, the HUMAN opens a PR on the main winder.ai repo that embeds the demo in the anchored page

## When updating an existing demo

- Re-run evals on a clear-cut trigger (model version bump, dataset refresh, pipeline change). Don't drift the numbers.
- Update the `(run <DATE>)` line in the README.
- If the demo's anchored page on winder.ai shows out-of-date numbers, fix that page in the main repo as part of the same change.
