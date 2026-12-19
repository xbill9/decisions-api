# Decisions API vs generative backends — 2026-12-18-194147

48 hand-labeled support tickets, 3 questions each, one request per ticket per backend.
Models: decisions=`gemini-decision-2`, gemma=`/home/xbill/models/gemma-4-E2B-it-qat-q4_0-exact-v2/gemma-4-E2B-it-q4_0-exact.gguf` on i5-1340P igpu llama-server, Vulkan/CPU build 7182ef71e, --swa-full, flashlite=`gemini-3.5-flash-lite`, flash=`gemini-3.8-flash`, hydrogen=`gemini-4-hydrogen`.

| | gemma |
|---|---|
| dept correct | 43/48 (90%) |
| wants_refund correct | 46/48 (96%) |
| urgency correct | 39/48 (81%) |
| urgency_within_one correct | 48/48 (100%) |
| all_three correct | 36/48 (75%) |
| median latency | 3299 ms |
| p90 latency | 3312 ms |
| input tokens | 13,822 |
| output tokens | 1,680 |
| errors | 0 |
