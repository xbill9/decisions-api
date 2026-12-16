# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Demo of the Gemini Decisions API (`gemini-decision-2` by default; `gemini-decision-1` for comparison): an ADK agent (`triage_agent/`), a 48-ticket
benchmark against Gemini 3.8 Flash, Gemini 4 Hydrogen, Gemini 3.5 Flash-Lite and Gemma 4 E2B (`bench.py`), and a 1→100-question latency test
(`scale.py`). `make help` lists the commands.

## Decisions API

- Call it over REST (`POST /v1beta/decisions`, header `x-goog-api-key`), as `decide.decisions()` does, so
  measured latency stays comparable with every earlier run. The SDK's `client.decisions.create()` (needs
  `google-genai>=3.2`) also works now: google-adk 2.16.1 accepts `google-genai>=2.34,<4`, and 3.9.0 is
  installed with `client.decisions` present (checked 2026-12-16). ADK no longer forces `google-genai<3`.
- Key: `GEMINI_API_KEY`, else `GOOGLE_API_KEY`, else `~/gemini.key` (see `decide.api_key()`).
- Answer shapes: `noul` is P(yes): 0–1 on decision-2, 0.01–0.99 on decision-1 — never assert the bounds; `choice` returns `choice` (there is no
  "winner" field) plus `probabilities`; `score` is a probability-weighted mean, not a level. Compare
  backends through `decide.pick()`, which takes the most likely level for `score`.
- Question keys must match `[A-Za-z0-9_-]{1,64}`; 1–1,000 questions; 2–255 choice options.

## Gemma backend

- `decide.gemma()` expects llama-server at `GEMMA_URL` (default `http://127.0.0.1:8080`). Start it with
  `make gemma` (drives `~/gemma4-dev/local-llamacpp-cpu-2b-q4_0`) and check `curl 127.0.0.1:8080/health`
  before running anything that uses Gemma.
- It is CPU-only on a laptop that throttles: never run `bench.py` and `scale.py` at the same time, or
  anything else heavy while they run — Gemma latency will be wrong.

## Results and numbers

- Every number in README.md comes from a `results/<run>/summary.md|json` file or is computed by a
  script from `rows.jsonl`. Never hand-compute or type in a figure; never edit files under `results/`.
- The answer key in `tickets.py` is hand-written. Changing a label or a question invalidates earlier
  runs — re-run `make bench` and update the README from the new summary. `wants_refund` is True only
  for an explicit ask for money back or a chargeback threat.
- To re-run and publish results, use `/refresh-results`.
- Agent cutoffs (`triage_agent/agent.py` `CUTOFFS`) are per model and per question. Switching or
  re-labelling means re-deriving them with `cutoff.py` on a fresh bench run.

## Code

- Lint: `ruff check .` (config in `ruff.toml`). Do not run `ruff format` across the repo.
- Test: `make test` — offline only (httpx.MockTransport), no key, network or Gemma needed. Keep new tests offline;
  `test_tickets_are_unique_and_counted` pins the ticket count the README quotes.
