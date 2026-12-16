# Decisions API vs generative backends — 2026-12-16-142844

48 hand-labeled support tickets, 3 questions each, one request per ticket per backend.
Models: decisions=`gemini-decision-1`, gemma=`None` on local CPU llama-server, flashlite=`gemini-3.5-flash-lite`, flash=`gemini-3.8-flash`, hydrogen=`gemini-4-hydrogen`.

| | decisions |
|---|---|
| dept correct | 46/48 (96%) |
| wants_refund correct | 47/48 (98%) |
| urgency correct | 31/48 (65%) |
| urgency_within_one correct | 48/48 (100%) |
| all_three correct | 29/48 (60%) |
| median latency | 178 ms |
| p90 latency | 232 ms |
| input tokens | 17,950 |
| output tokens | 0 |
| errors | 0 |

Decisions API cost for the run: $0.001795 (17,950 input tokens at $0.1/1M).

Decisions API, split by its confidence score (threshold 0.7):

| question | confident: correct/n | unsure: correct/n |
|---|---|---|
| dept | 41/42 | 5/6 |
| wants_refund | 46/46 | 1/2 |
| urgency | 23/23 | 8/25 |
