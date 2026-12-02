# Results

All numbers are from our four DGX Sparks (GB10, 128 GB each) on one 200 GbE switch, TP4. Temperature 0, thinking
off, 512 output tokens with `ignore_eos` unless stated. "Prefill" is prompt tokens divided by time to first token,
measured at the client. Times are US Central.

## Build 64, Dec 2, 2026 (the final run)

Measured with [scripts/bench_ink.py](../scripts/bench_ink.py)'s test on a clean boot, in the same session as two
runner-up builds (44 and 51) run the same way, each after a full stop. Raw summary:
[results/b64-dec2-summary.json](../results/b64-dec2-summary.json).

| Test | Result | Notes |
|---|---:|---|
| One-user code decode, 3 prompts | **93.74** tok/s median | per prompt 75.63 / 93.74 / 95.40 |
| One-user prose decode, 3 prompts | **53.14** tok/s median | 50.41 / 53.14 / 53.53 |
| One-user code, 1 prompt x 5 | 80.08 tok/s decode, 76.93 wall | time to first token 0.27 s |
| One-user prose, 1 prompt x 5 | 54.10 tok/s decode, 52.51 wall | |
| Two users, code | 106.18 total, **58.05** per user (53.09 to 63.01) | per-user decode median 61.39 |
| Two users, prose | 79.65 total, 40.42 per user | |
| Eight users, code | **122.81** total, 18.48 per user | first token 1.80 s |
| Eight users, prose | **111.55** total, 14.57 per user | first token 2.08 s |
| Prefill 4K (3,990 tokens) | **4,087** tok/s, 0.98 s | single run, 12 tokens cached |
| Prefill 32K (31,882 tokens) | **5,485** tok/s, 5.81 s | single run, 12 tokens cached |
| Prefill 128K (124,081 tokens) | **4,981** tok/s, 24.91 s | single run, 12 tokens cached |
| 108K needle (114,111 tokens) | pass | 5,018 tok/s |
| 128K recall at 10% / 50% / 90% | **2 of 3** | the 10% case returned an empty reply |
| 131 API checks | **125 of 131** | see below |

**128K recall retest (same day, same live build, same prompts, 5 rounds):** 15 of 15 passed. Round 1 was fully cold
(5,050 / 5,109 / 5,104 tok/s) and passed 3 of 3, including the prompt that came back empty above. Rounds 2 to 5 hit
the prompt cache (about 0.09 s each), so they test the answer, not the prompt reading.

**The six API misses:** `test_param_value_rejected[temperature--300]`, `test_param_value_rejected[top_p-42]`, and
`test_malformed_request_rejected` for an invalid `tool_choice` (streaming and non-streaming): the engine accepts or
clamps these instead of returning HTTP 400, as the stock build does. Plus two `test_tool_choice_auto` cases where the
model called the tool without any reasoning text first (`opencode_edit_ts_api` non-streaming and
`opencode_edit_yaml_deploy` streaming). Which tool cases miss changes from build to build.

**AIME 2026, 30 problems, 8 at a time (Dec 2, build 64):** 27 of 30. Two requests timed out and one hit the 32K token
cap; all 27 that finished were correct. 256,413 completion tokens in 2,290 s.

**Vision (Dec 2, build 64):** pass. A PNG of three colored shapes was described as "Red, green, blue." in 0.36 s.

**An earlier build 64 run (Dec 2, before the final run, a slightly different prompt set):** prefill 4,115 / 5,601 /
5,014 tok/s. We quote the final run's lower numbers as the headline; this earlier run is a single-run peak.

## The three finalists, same test, same session

| | Build 44 | Build 51 | Build 64 |
|---|---:|---:|---:|
| Prefill 4K / 32K / 128K | 3,775 / 4,656 / 4,164 | 3,899 / 4,986 / 4,411 | **4,087 / 5,485 / 4,981** |
| One-user code, 3 prompts | 95.69 | **96.48** | 93.74 |
| One-user code, 1 prompt x 5 | 80.65 | **81.00** | 80.08 |
| Two users, code, per user | 58.25 | **58.51** | 58.05 |
| Eight users, code, total | **125.33** | 124.18 | 122.81 |
| 128K recall | 3/3 | 3/3 | 2/3 (15/15 on retest) |
| 131 API checks | 125 | **126** | 125 |

Decode is a tie within noise; build 64 reads prompts 5 to 13% faster than the next best (more at longer prompts). We picked build 64.

## Stock Inkling 2 Small on the same cluster (Dec 1)

inkling2-sparks v0.3, unmodified engine, with `MAX_STREAMS=8`, `MEMORY_RESERVE_GIB=4`, `TF_TP_ROCE_FAST=1`,
`TF_INK2_GRAPHS_MAX=128`. Five-repeat medians on one prompt per kind (a different test script from the Dec 2 run).
Raw summary: [results/stock-v03-dec1-summary.json](../results/stock-v03-dec1-summary.json).

| Test | Result |
|---|---:|
| One-user prose / code | 43.50 / 62.31 tok/s |
| Prefill 4K / 32K / 128K | 2,002 / 1,910 / 1,461 tok/s (128K in 87.0 s) |
| Two users, code | 97.50 total, 50.08 per user |
| Eight users, prose / code | 100.70 / 102.41 total |
| 128K recall | 3 of 3 |
| 131 API checks | 125 of 131 |
| AIME 2026 at 8 users | 21 of 30 (9 hit the client time limit) |

## DeepSeek V4.1 Flash, 1120 reference

[christopherowen/spark-ds41f](https://github.com/christopherowen/spark-ds41f) tag `spark-ds41f-1120`, lossless
`DeepSeek-V4.1-Flash-1017` weights, TP4 on the same four Sparks and switch, `--max-num-seqs 2`, 1M context. Raw
summary: [results/deepseek-1120-reference.json](../results/deepseek-1120-reference.json).

| Test | Result | Date and method |
|---|---:|---|
| One-user prose / code | 83.45 / 108.25 tok/s | Nov 20; 5 repeats, cold, thinking off |
| Prefill 4K / 32K / 128K | 5,990 / 9,351 / 9,896 tok/s | Nov 20; 5 repeats, 0 cached tokens |
| Two users | 119.83 total (63.75 to 65.30 per request) | Nov 22; 256-token replies, distinct prompts |
| Users at once | 2 (more are queued) | |
| 131 API checks | 102 of 131 | Dec 1; same suite as Inkling. 24 of the 29 misses were turns with no reasoning text |
| AIME 2026 at 8 users | 28 of 30 | Dec 1; same harness, queued two at a time |

These DeepSeek runs used its own test scripts, not bench_ink.py, so compare them as "same cluster, similar method",
not as an identical test. The two-user figures in particular are not like for like (shorter replies, different
prompts).
