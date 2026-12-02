# Benchmark method

[scripts/bench_ink.py](../scripts/bench_ink.py) is the test behind the Dec 2 numbers. It talks to the
OpenAI-compatible endpoint over plain HTTP with streaming on.

## Rules we followed

- One deployment on the GPUs. Full stop and start of all four ranks between builds or settings.
- A one-line warm-up request after boot, then the test. No file copies to any Spark while it runs.
- Temperature 0, thinking off (`chat_template_kwargs.enable_thinking=false`), and for decode tests 512 output tokens
  with `ignore_eos`, so every run generates the same amount.
- A fixed tag (`FIXED_TS=20261202`) so every build gets byte-identical prompts.

## Metrics

| Name | Definition |
|---|---|
| Decode tok/s | (completion tokens minus 1) divided by (wall time minus time to first token) |
| Wall tok/s | completion tokens divided by total request time |
| Prefill tok/s | prompt tokens divided by time to first token, at the client |
| Total tok/s (2 or 8 users) | all completion tokens divided by the time from first request sent to last reply done |
| Per user | each request's wall tok/s; the median is reported |

## Tests

| Test | What it sends |
|---|---|
| One-user decode | Three different code prompts and three prose prompts, once each; median |
| Prefill | Synthetic telemetry log lines (about 42.8 tokens each) sized to about 4K, 32K and 127.5K tokens, one run each, asking for `OK` |
| C1 | One code and one prose prompt, five times each with a different nonce line |
| C2, C8 | The same prompts with a per-stream nonce, sent at once |
| 108K needle | A passkey in the middle of about 114K tokens of log lines |
| 128K recall | A passkey at 10%, 50% and 90% of about 115K to 117K tokens; 12 s pause before each |

The prompt cache matters: the engine reuses matching prefixes. Our prefill runs showed 12 cached tokens (a short shared
prefix), which is negligible at 32K and above. A repeated identical long prompt comes back from cache in
under 0.1 s, so only the first run of a long prompt measures prompt reading.

## Quality tests not included here

- **131 API checks:** an OpenAI-API conformance suite (request contract, response contract, tool protocol) run with
  pytest against the endpoint. We did not package it.
- **AIME 2026:** the 30 problems of `math-ai/aime26` from Hugging Face, the model's default thinking, temperature 0,
  32,768 max tokens, eight requests at a time, a client time limit per request, and the `\boxed{}` integer compared
  with the answer.
