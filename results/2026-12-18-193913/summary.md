# Decisions API vs generative backends — 2026-12-18-193913

48 hand-labeled support tickets, 3 questions each, one request per ticket per backend.
Models: decisions=`gemini-decision-2`, gemma=`/home/xbill/models/gemma-4-E2B-it-qat-q4_0-exact-v2/gemma-4-E2B-it-q4_0-exact.gguf` on i5-1340P igpu llama-server, Vulkan/CPU build 7182ef71e, --swa-full, flashlite=`gemini-3.5-flash-lite`, flash=`gemini-3.8-flash`, hydrogen=`gemini-4-hydrogen`.

| | gemma_probs |
|---|---|
| dept correct | 40/48 (83%) |
| wants_refund correct | 42/48 (88%) |
| urgency correct | 30/48 (62%) |
| urgency_within_one correct | 48/48 (100%) |
| all_three correct | 25/48 (52%) |
| median latency | 565 ms |
| p90 latency | 629 ms |
| input tokens | 39,402 |
| output tokens | 0 |
| errors | 0 |

gemma_probs, split by its confidence score (threshold 0.7):

| question | confident: correct/n | unsure: correct/n |
|---|---|---|
| dept | 38/44 | 2/4 |
| wants_refund | 38/41 | 4/7 |
| urgency | 19/27 | 11/21 |
