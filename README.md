<p align="center">
  <img src="docs/images/ink-results.png" alt="Bar charts: Inkling 2 Small on four DGX Sparks, stock vs tuned build 64, with DeepSeek V4.1 Flash (1120 recipe) as dashed reference lines. One user: 53.1 tok/s prose, 93.7 tok/s code. Eight users: 111.5 prose, 122.8 code. Prefill: 4,087 / 5,485 / 4,981 tok/s at 4K / 32K / 128K." width="100%">
</p>

<h1 align="center">spark-inkling-2-small</h1>

<p align="center"><b>Thinking Machines' Inkling 2 Small on four NVIDIA DGX Sparks: 94 tok/s for code, about 5,000 tok/s prompt reading at 32K and 128K, eight users at once, images in.</b></p>

<p align="center">
  <a href="LICENSE"><img alt="License: Apache-2.0" src="https://img.shields.io/badge/license-Apache--2.0-blue"></a>
  <img alt="Hardware: 4x DGX Spark (GB10)" src="https://img.shields.io/badge/hardware-4x%20DGX%20Spark%20(GB10)-76b900">
  <a href="https://huggingface.co/thinkingmachines/Inkling-2-Small"><img alt="Model: Inkling 2 Small" src="https://img.shields.io/badge/model-Inkling%202%20Small-6e40c9"></a>
  <img alt="Engine: TensorFold, TP4" src="https://img.shields.io/badge/engine-TensorFold%20TP4-30a2ff">
  <img alt="Measured: December 2026" src="https://img.shields.io/badge/measured-Dec%202026-555">
</p>

**About the chart.** Grey bars are Inkling 2 Small on the stock
[inkling2-sparks v0.3](https://github.com/swbiggart/inkling2-sparks) recipe with our launch settings (eight streams,
Dec 1). Cyan bars are our tuned engine, build 64, measured Dec 2. The dashed orange lines are a different model,
DeepSeek V4.1 Flash on the [1120 recipe](https://github.com/christopherowen/spark-ds41f), on the same four Sparks,
shown for scale. The three columns did not all use the same test script; the footnote in the chart and
[docs/results.md](docs/results.md) say which number came from where.

---

**Start here** (about five minutes): [What this is](#what-this-is) · [Results](#results) · [How it compares to DeepSeek V4.1 Flash](#how-it-compares-to-deepseek-v41-flash) · [What you need](#what-you-need) · [Set it up with your agent](#set-it-up-with-your-agent) · [Using it](#using-it)

**Going deeper** (optional): [How it works](#how-it-works) · [What we changed](#what-we-changed) · [What didn't work](#what-didnt-work) · [Honest limitations](#honest-limitations) · [Reproducing our benchmarks](#reproducing-our-benchmarks) · [Repo map](#repo-map) · [Credits](#credits)

---

# Start here

## What this is

The recipe and the evidence from two days of tuning [Inkling 2 Small](https://huggingface.co/thinkingmachines/Inkling-2-Small)
on a four-Spark cluster (Dec 1 and 2, 2026). It sits on top of the excellent
[swbiggart/inkling2-sparks](https://github.com/swbiggart/inkling2-sparks) v0.3 recipe, which runs the model on
[TensorFold](https://github.com/ashhart/TensorFold)'s native engine across four Sparks. We kept that recipe as is and
changed the engine: one patch ([patches/](patches/)) that is the result of 64 builds of kernel and scheduling work, a handful of launch
settings, and the scripts that measured everything. It also lists the ideas that did not survive testing.

It's written so you can hand it to a coding agent (Codex, Claude Code, or similar) and let it do the setup.

No weights, images or binaries are included. Everything is downloaded from the original publishers, and you build
the engine yourself from public source plus our patch.

## Results

Measured on our four Sparks on Dec 2, 2026, with one test script run the same way against the final build and two
runner-up builds. Temperature 0, thinking off, 512 output tokens.

| What we measured | Result | What it means in practice |
|---|---:|---|
| Writing code, one user | **93.7 tok/s** | A 500-token function arrives in under 6 seconds. |
| Writing prose, one user | **53.1 tok/s** | A 500-token answer in about 10 seconds. Faster than you read. |
| Two users at once, code | **58.1 tok/s each** (106.2 total) | Two people coding side by side barely notice each other. |
| Eight users at once, total | **122.8 tok/s** code, **111.6 tok/s** prose | Each person still gets 14 to 19 tok/s; first word in about 2 s. |
| Reading a 4K-token prompt | **1.0 s** (4,087 tok/s) | A long email or a couple of source files: instant. |
| Reading a 32K-token prompt | **5.8 s** (5,485 tok/s) | A mid-size module or a long document. |
| Reading a 128K-token prompt | **24.9 s** (4,981 tok/s) | A large slice of a repo. The stock recipe took 87 s. |
| Context | **128K tokens** per user, **8 users** at full length | All eight users can have a full 128K conversation at once. |
| Finding a fact in a long prompt | 108K needle: pass. 128K at three positions: 2 of 3, then 15 of 15 on a retest | See [Honest limitations](#honest-limitations) for the one miss. |
| Quality | **125/131** API checks, **27/30** AIME 2026 at 8 users | Same 125/131 as the stock build. The stock build scored 21/30 on the same AIME test, with 9 of 30 hitting the time limit. |
| Images | **Pass** | PNG, JPEG and WebP in, from the upstream recipe's vision support. |

> [!NOTE]
> **Read these numbers fairly.** The one-user code figure is the median of three different code prompts. On a second
> test that repeats one code prompt five times, the same build measured 80.1 tok/s, so your speed depends on what you
> ask for: speculative decoding guesses ahead, and some text is easier to guess than other text. Prompt reading
> figures are prompt tokens divided by time to first token, measured at the client, one run each. Full tables,
> ranges and dates: [docs/results.md](docs/results.md).

**Against our own goals**, plainly:

| Goal | Result | |
|---|---:|---|
| Prompt reading at 32K of 5,000 tok/s or more | 5,485 | Met |
| Prompt reading at 128K of 5,000 tok/s or more | 4,981 (5,014 in an earlier single run) | Essentially met, just under on the final run |
| 125 or more of the 131 API checks | 125 | Met |
| 24 or more of 30 on AIME at 8 users | 27 | Met |
| Code decode of 100 tok/s or more, one user | 93.7 | **Not met** |
| 60 tok/s or more per user with two users | 58.1 | **Not met** |

## How it compares to DeepSeek V4.1 Flash

Most people choosing a model for four Sparks will compare this with DeepSeek V4.1 Flash. We ran that too, on the same
cluster, with the [1120 recipe](https://github.com/christopherowen/spark-ds41f). Short version: **DeepSeek is faster;
Inkling is better behaved as an API, serves more people at once, and reads images.**

| | Inkling 2 Small, build 64 | DeepSeek V4.1 Flash, 1120 |
|---|---:|---:|
| Code, one user | 93.7 tok/s | **108.3 tok/s** |
| Prose, one user | 53.1 tok/s | **83.5 tok/s** |
| Reading 32K / 128K | 5,485 / 4,981 tok/s | **9,351 / 9,896 tok/s** |
| Users at once | **8** | 2 |
| 131 API checks | **125** | 102 |
| AIME 2026, 30 problems at 8 users | 27 | **28** |
| Image input | **Yes** | Not tested (text-only serving) |

Why the gap: DeepSeek V4.1 Flash reads roughly half as many bytes per generated token, and its design reads prompts
with a smaller part of the model. By our estimate from the published model configs, that's a property of the two models, not a tuning gap we left on the table. Most of
DeepSeek's misses on the API checks were tool-call turns that came back without any reasoning text. The DeepSeek
numbers come from its own test runs (Nov 20 to Dec 1), not the exact script used for the Inkling column. Details in
[docs/results.md](docs/results.md#deepseek-v41-flash-1120-reference).

## What you need

- **Four DGX Sparks** (GB10, 128 GB each) that already run the stock
  [inkling2-sparks v0.3](https://github.com/swbiggart/inkling2-sparks) recipe, or meet its requirements: NVIDIA's
  Ubuntu 24.04 based OS, driver 580 or newer, a ConnectX-7 200G port on each, and about 100 GiB free under the
  install folder on every Spark.
- **A 200 GbE switch** with RoCE between them (we used one switch, MTU 9000). The upstream recipe explains the fabric.
- **One machine with Docker** to build the engine (any Spark works; no GPU is needed to compile).
- **A control machine** with key-based SSH to all four Sparks. Keep at least 60 GB free on every disk beyond what the
  recipe needs.

## Set it up with your agent

Clone the repo, open your coding agent in it, and paste this:

```text
Read AGENTS.md and README.md in this repo, then set up Inkling 2 Small build 64 on my four
DGX Sparks.

My Sparks (SSH aliases, in rank order; the first one serves the API): spark1 spark2 spark3 spark4

Work in this order and stop to ask me before anything that downloads more than 10 GB, builds a
container image, stops a running model, or needs sudo:
1. Preflight: check SSH, GPUs, disk, the RoCE fabric and anything already serving. Show me what
   you found.
2. Install the stock inkling2-sparks v0.3 recipe (or confirm my existing install) and get it
   serving. Record its numbers with scripts/bench_ink.py as my baseline.
3. Build the build-64 engine with scripts/build-b64.sh and check that the patch applied cleanly.
4. Stop the model, install the two new binaries on all four Sparks, confirm the hashes match on
   every Spark, add configs/b64-overrides.conf to my config, and start it again.
5. Run the smoke checks in AGENTS.md, then the benchmark, and compare against docs/results.md.

Follow every hard rule in AGENTS.md. Tell me plainly if something doesn't match what this repo
says, and don't guess.
```

That's the whole setup from your side. [AGENTS.md](AGENTS.md) holds the steps, checks and hard rules your agent will
follow.

> [!TIP]
> **Why an agent?** A four-node cluster has a lot of state: which model owns the GPUs, which build is on which Spark,
> how full each disk is, whether a benchmark ran on a clean boot. This whole project ran through a coding agent with
> written rules, 64 builds in about two days, and the rules mattered as much as any kernel. AGENTS.md is those rules,
> cleaned up.

**Doing it by hand** is the same five steps: install the upstream recipe, run `scripts/build-b64.sh`, copy
`tensorfold-native` and `tf-inkling2-decode` into the recipe's `bin/` folder on every Spark, add the lines from
`configs/b64-overrides.conf` to your config, then `./setup.sh <your config> stop config start`. Commands are in
[docs/manual-setup.md](docs/manual-setup.md).

## Using it

Once it's up, Inkling is an OpenAI-compatible endpoint on the first Spark (loopback only unless you open it up; see
the upstream README's section on API keys before you do):

```bash
curl http://<SPARK1_LAN_IP>:8890/v1/chat/completions -H 'Content-Type: application/json' -d '{
  "model": "<MODEL_ID>",
  "messages": [{"role": "user", "content": "Write a Python function that merges overlapping intervals."}]
}'
```

`<MODEL_ID>` is whatever `GET /v1/models` reports (with the recipe's split-expert folder ours was `model-split`).
Point any OpenAI-compatible tool at `http://<SPARK1_LAN_IP>:8890/v1`. Tool calling, structured output and image
input work. To turn thinking off for a request, add `"chat_template_kwargs": {"enable_thinking": false}`
([configs/thinking-off-request.json](configs/thinking-off-request.json)).

---

# Going deeper

Everything below is optional. It explains how the numbers above came about and what we learned along the way.

## How it works

Inkling 2 Small is a mixture-of-experts model: 594B parameters in total, about 17B used for each token (8 of 384
experts in each of 48 layers). The upstream recipe splits it across four Sparks (tensor parallel 4) and uses the
drafter that ships inside the checkpoint (DSpark) to guess up to eight tokens ahead and check them in one pass.

On a Spark, generating text is mostly limited by how many bytes each token drags through memory, and reading a prompt
is limited by how well the math kernels use the GPU. The stock engine is built for exactness first: fp32 attention
arithmetic, fixed-order sums, and small prompt chunks. That makes it very predictable and fairly slow at reading long
prompts (1,461 tok/s at 128K). Most of our work went there:

1. **Fewer bytes.** We convert the attention, dense and output-head weights from BF16 to 8-bit MXFP8 when the model
   loads, and the last eight expert layers from 8-bit to 4-bit NVFP4 to match the other forty. The files on disk are
   untouched. This freed about 16 GiB per Spark, which is what lets eight full 128K users fit, and lifted one-user
   decode by about a fifth.
2. **Better kernels for reading prompts.** New FlashAttention kernels that use the tensor cores (FP8 for the score
   math), native Blackwell FP8 and FP4 matrix multiplies for the dense layers and the experts, a tensor-core router,
   bigger prompt chunks (16,384 tokens), and many fused steps that stop writing intermediate results to memory.
3. **Hiding the network.** Each prompt chunk needs the four Sparks to exchange data several times per layer. We send
   that in BF16 instead of FP32 and overlap it with the expert math, so the GPUs are rarely waiting on RoCE.
4. **Cheaper guessing.** The drafter's own layers run in FP8 and are captured as CUDA graphs, and two ideas from
   [Vade](https://github.com/wappy-x/Vade) help it guess better on repetitive text and when several users draft at once.

Details, change by change: [docs/what-we-changed.md](docs/what-we-changed.md).

## What we changed

| Change | Measured effect at the step that added it (single runs) |
|---|---|
| MXFP8 attention, dense weights and output head; NVFP4 for expert layers 40 to 47, all at load time | One user: prose 44.3 to 52.0, code 64.1 to 78.6 tok/s; room for 8 full 128K streams |
| Prompt chunks of 16,384 tokens instead of 2,048 | 128K reading 2,256 to 2,474 tok/s for the last doubling |
| Tensor-core router | Router time per layer 21.4 ms to 5.8 ms; 32K reading 2,106 to 2,590 tok/s |
| New FlashAttention kernels (64 then 128 rows per block, FP8 score math, GQA-grouped, bias table removed) | Biggest steps at 128K: 1,962 to 2,410 (first kernel) and 3,221 to 3,459 tok/s (bias table removed) |
| Native SM121 FP8 and FP4 matrix multiplies, hardware FP4 conversion | 4K 2,586 to 2,753 and 32K 2,896 to 3,056 tok/s at the first native kernel |
| BF16 instead of FP32 for the prefill attention exchange; expert math overlapped with the exchange | 128K prompt time 45.8 s to 42.2 s for BF16 alone; the first expert-split overlap took it from 28.0 s to 26.8 s |
| Fused kernels that skip writing intermediate results (hundreds of GB of memory traffic per 128K prompt) | 1 to 10% each; the largest was 3,502 to 3,869 tok/s at 128K |
| DSpark drafter in FP8 and captured as CUDA graphs; Vade's suffix lookup and batched multi-user drafting | One-user code reached 89.5 tok/s by build 18 (stock 62.3); batched drafting +25 to 37% at eight users |
| Launch settings: 8 streams, `TF_INK2_DSPARK_FP8=all`, `TF_INK2_XOVERLAP_SPLIT=10`, 4 NCCL channels | See [configs/b64-overrides.conf](configs/b64-overrides.conf) |

The model's weights files are never modified. The load-time conversions above do change the numbers the GPU computes
with, so this build does not give token-for-token the same answers as the stock recipe. Every kept change had to keep
the API checks at 125 of 131 or better.

## What didn't work

We tried more than we kept. The short version, with the full list in
[docs/what-we-changed.md](docs/what-we-changed.md#what-didnt-work):

| Idea | What happened |
|---|---|
| 8-bit router | Produced an empty answer on the sanity check. Reverted to the exact BF16 router. |
| Fast approximate `tanh` in the activation | 2 extra API check failures. Reverted. |
| Asynchronous key/value copies in the attention kernel | 124 of 131 API checks, below our bar. Reverted. |
| Register-only normalization scales | Also 124 of 131. Reverted. |
| Splitting expert work in two halves that each reread the weights | Rereading cost more than the overlap saved. A later version that splits by expert instead worked. |
| Deeper pipelines and bigger shared-memory tiles (several attempts) | The Spark's GPU could then fit only one block per SM; slower every time. |
| Atomic adds to merge expert outputs | Cache contention made 4K and 32K slower. |
| Exchange split of 12, 2 or 8 NCCL channels | All slower than split 10 with 4 channels. |
| Early draft abort from Vade | Its sync point cost more than it saved here; turned off (`TF_INK2_ABORT_BELOW=0`). |
| Getting single-user code past 100 tok/s | One build reached a 100.7 median on an older test, but on the identical Dec 2 test it measured 95.7. Not reached. |

## Honest limitations

- **Two goals were missed.** One-user code decode is 93.7 tok/s against a goal of 100, and two-user speed is 58.1 per
  user against a goal of 60. Our analysis is that going further needs a drafter trained on code, or lower-precision
  weights than we were willing to use. That is an inference from byte counts, not something we tested.
- **DeepSeek V4.1 Flash is faster.** About 1.2x on code, 1.6x on prose and nearly 2x on prompt reading, on the same
  cluster. If raw speed for one or two users is all you need, it's the faster choice.
- **One recall miss.** On the final run, the 128K test with the fact near the beginning came back empty. A retest
  passed 3 of 3 cold and 12 of 12 more with the prompt cached. We could not reproduce the miss, but it happened.
- **The six API check misses.** Four are the server accepting out-of-range values (like `temperature: -300`) instead
  of rejecting them; the stock engine does the same. Two are tool calls made without any reasoning text first. Which
  two tool cases miss changes from build to build.
- **AIME misses.** Of the three misses at eight users, two hit our client's time limit and one hit the 32K token cap.
  All 27 answers that finished were correct.
- **Not bit-exact.** The upstream recipe guarantees exact tokens against its reference; this build does not, because of
  the 8-bit and 4-bit conversions at load time. Expect upstream's token-for-token checks to differ; we did not run them on build 64.
- **Short-run measurements.** Prompt reading figures are single runs. Differences under about 3% between builds are
  noise. Your Sparks, switch and thermals will move the numbers.
- **Four Sparks and a switch.** We never ran this on two Sparks or a switchless ring.
- **Your binary hash will differ.** Our engine's `tensorfold-native` had sha256 `47f11498c46b...`. Upstream notes
  that symbol names change from build to build, so compare behaviour, not hashes, against ours.

## Reproducing our benchmarks

```bash
python3 scripts/bench_ink.py --url http://<SPARK1_LAN_IP>:8890 --model <MODEL_ID> --label mine --out runs/mine.json
```

This is the Dec 2 test: three code and three prose prompts for one-user decode, prompt reading at 4K, 32K and 128K,
five repeats of one prompt per kind at one user, two and eight users at once, a 108K needle and a 128K test at three
positions. It needs only Python 3. Restart the model before each run, and never run it while files are being copied
to any Spark. Method and metric definitions: [docs/benchmark-method.md](docs/benchmark-method.md).

The 131 API checks and AIME 2026 runs use separate harnesses we did not package here; their raw summaries are in
[results/](results/).

## Repo map

| Path | What's in it |
|---|---|
| [AGENTS.md](AGENTS.md) | Instructions for your coding agent: steps, checks, hard rules |
| [patches/](patches/) | The build 64 engine patch, on top of inkling2-sparks v0.3's engine tree |
| [scripts/build-b64.sh](scripts/build-b64.sh) | Builds the patched engine in the upstream toolchain image |
| [scripts/bench_ink.py](scripts/bench_ink.py) | The benchmark used for the results above |
| [configs/](configs/) | Launch settings to add to the upstream config, and a thinking-off request |
| [docs/](docs/) | Results, what we changed and what didn't work, manual setup, method |
| [results/](results/) | Machine-readable summaries of the measured runs |

## Credits

- [Thinking Machines](https://huggingface.co/thinkingmachines) for Inkling 2 Small, its vision tower and the bundled
  DSpark drafter (Apache-2.0).
- [swbiggart/inkling2-sparks](https://github.com/swbiggart/inkling2-sparks) for the four-Spark recipe, the Inkling 2
  family patches for TensorFold, the release tooling and the benchmark ideas this repo builds on. Our patch applies to
  its v0.3 engine tree.
- [ashhart/TensorFold](https://github.com/ashhart/TensorFold) (TensorFold contributors), the native engine
  underneath, and [kortexa-ai/TensorFold](https://github.com/kortexa-ai/TensorFold), whose fp32 attention the
  Inkling 2 attention core follows.
- [wappy-x/Vade](https://github.com/wappy-x/Vade) for the exact suffix-lookup drafting and batched multi-user
  drafting ideas.
- [christopherowen/spark-ds41f](https://github.com/christopherowen/spark-ds41f) for the DeepSeek V4.1 Flash recipe
  we compared against.
- [NCCL](https://github.com/NVIDIA/nccl), [xgrammar](https://github.com/mlc-ai/xgrammar) and
  [NVIDIA's DGX Spark playbooks](https://github.com/NVIDIA/dgx-spark-playbooks).

## License

Apache-2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE). The patch modifies Apache-2.0 TensorFold and inkling2-sparks
source files.
