# Decisions API vs generative backends — 2026-12-18-195017

48 hand-labeled support tickets, 3 questions each, one request per ticket per backend.
Models: decisions=`gemini-decision-2`, gemma=`/home/xbill/models/gemma-4-E2B-it-qat-q4_0-exact-v2/gemma-4-E2B-it-q4_0-exact.gguf` on i5-1340P igpu llama-server, Vulkan/CPU build 7182ef71e, --swa-full, flashlite=`gemini-3.5-flash-lite`, flash=`gemini-3.8-flash`, hydrogen=`gemini-4-hydrogen`.

| | gemma_jp |
|---|---|
| dept correct | 42/48 (88%) |
| wants_refund correct | 46/48 (96%) |
| urgency correct | 38/48 (79%) |
| urgency_within_one correct | 48/48 (100%) |
| all_three correct | 35/48 (73%) |
| median latency | 1439 ms |
| p90 latency | 1469 ms |
| input tokens | 43,866 |
| output tokens | 0 |
| errors | 0 |

gemma_jp, split by its confidence score (threshold 0.7):

| question | confident: correct/n | unsure: correct/n |
|---|---|---|
| dept | 41/45 | 1/3 |
| wants_refund | 46/47 | 0/1 |
| urgency | 33/41 | 5/7 |
