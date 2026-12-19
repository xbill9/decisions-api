# Decisions API vs generative backends — 2026-12-18-193944

48 hand-labeled support tickets, 3 questions each, one request per ticket per backend.
Models: decisions=`gemini-decision-2`, gemma=`/home/xbill/models/gemma-4-E2B-it-qat-q4_0-exact-v2/gemma-4-E2B-it-q4_0-exact.gguf` on i5-1340P igpu llama-server, Vulkan/CPU build 7182ef71e, --swa-full, flashlite=`gemini-3.5-flash-lite`, flash=`gemini-3.8-flash`, hydrogen=`gemini-4-hydrogen`.

| | gemma_qf |
|---|---|
| dept correct | 41/48 (85%) |
| wants_refund correct | 48/48 (100%) |
| urgency correct | 37/48 (77%) |
| urgency_within_one correct | 47/48 (98%) |
| all_three correct | 33/48 (69%) |
| median latency | 2452 ms |
| p90 latency | 2468 ms |
| input tokens | 13,966 |
| output tokens | 1,680 |
| errors | 0 |
