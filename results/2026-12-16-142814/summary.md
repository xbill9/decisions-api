# Decisions API vs generative backends — 2026-12-16-142814

48 hand-labeled support tickets, 3 questions each, one request per ticket per backend.
Models: decisions=`gemini-decision-2`, gemma=`None` on local CPU llama-server, flashlite=`gemini-3.5-flash-lite`, flash=`gemini-3.8-flash`, hydrogen=`gemini-4-hydrogen`.

| | decisions |
|---|---|
| dept correct | 44/48 (92%) |
| wants_refund correct | 48/48 (100%) |
| urgency correct | 42/48 (88%) |
| urgency_within_one correct | 48/48 (100%) |
| all_three correct | 39/48 (81%) |
| median latency | 139 ms |
| p90 latency | 168 ms |
| input tokens | 16,941 |
| output tokens | 0 |
| errors | 0 |

Decisions API cost for the run: $0.001694 (16,941 input tokens at $0.1/1M).

Decisions API, split by its confidence score (threshold 0.7):

| question | confident: correct/n | unsure: correct/n |
|---|---|---|
| dept | 40/41 | 4/7 |
| wants_refund | 48/48 | 0/0 |
| urgency | 19/19 | 23/29 |
