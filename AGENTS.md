# AGENTS.md: running Inkling 2 Small build 64 on four DGX Sparks

You are helping someone run Thinking Machines' Inkling 2 Small across four DGX Sparks with tensor parallelism 4,
using the inkling2-sparks v0.3 recipe plus this repo's engine patch and settings. Read README.md for context. This
file is your operating manual.

Work step by step, verify each step before the next, and report what you actually observed. If something doesn't
match this file, stop and tell the user. Do not guess, and do not paper over a failed check.

## Hard rules

1. **One model owns the GPUs.** Before starting anything, check all four Sparks for running containers, services or
   GPU processes (`docker ps`, `nvidia-smi`, the recipe's `status`). If something is running, show the user what it
   is and ask before stopping it. Never run two deployments at once.
2. **No copies during tests.** Never download, copy or move weights, binaries or images while a benchmark or quality
   test is running on any Spark. Finish all transfers first.
3. **Restart after staging.** After any large copy to a Spark, restart the model before measuring anything.
4. **Fully stop between benchmark configs.** Stop all four ranks and confirm the GPUs are idle before starting a
   different build or setting. Never compare two configs from the same boot.
5. **Watch the disk.** Before any download, copy or build, check `df -h` on all four. Tell the user if any Spark is
   at 90% used or more, or has under 60 GB free, and don't start the transfer.
6. **Same engine everywhere.** All four Sparks must run byte-identical `tensorfold-native` and
   `tf-inkling2-decode`. Check `sha256sum` on every Spark after copying; the ranks also compare hashes and refuse to
   start if they differ.
7. **Don't change the platform.** No driver, firmware, kernel, network, switch or QoS changes. If the upstream
   recipe's fabric check fails, say so and point the user to its fabric guide; don't improvise.
8. **Don't change the weights.** No re-quantization, merging or editing of the files on disk. Build 64 converts some
   weights to 8-bit and 4-bit formats in GPU memory at load time; that is the recipe. Nothing lower than 4-bit.
9. **Keep the known-good.** Keep the stock v0.3 binaries (rename them, for example `tensorfold-native.v03`) until
   build 64 has passed the checks in step 5. Rolling back is a copy and a restart.
10. **Ask first** before anything that downloads more than 10 GB, builds a container image, stops a running service,
    or needs `sudo`.
11. **Secrets stay private.** Never print, log or commit tokens, passwords, SSH keys, API keys or the filled-in recipe
    config. Use `<HF_TOKEN>` style placeholders in anything you show the user.
12. **Measure honestly.** Report medians with the raw runs next to them. Say which numbers you did not measure.

## Pinned versions

| Item | Pin |
|---|---|
| Model | `thinkingmachines/Inkling-2-Small` @ `aac974122acd33ddb0d3e1f54433a9c5dd2249ce` |
| Recipe | `swbiggart/inkling2-sparks` tag `v0.3` (commit `3542a8c00888c96dc94aef585ca7cbb5cac9d0c7`) |
| Engine base | upstream TensorFold `223da7659b2f1ec7a6fe666cb064d839382d6fce` + recipe patches 0001 to 0008, tree `3cc9020679827f14c9f85ca50814932b162b72de` |
| Our patch | `patches/0009-build64-prefill-and-decode.patch` (applies to that tree with `git apply`) |
| Toolchain | the recipe's `scripts/build-engine.Dockerfile` (CUDA 13.3.1, Zig 0.17.0) |

## Step 0: Preflight

On every Spark: SSH works, `nvidia-smi` shows the GB10 and no compute processes, `df -h` passes rule 5, and the
recipe's fabric check passes (`./setup.sh <CONFIG> status` once installed). Report anything already serving.

## Step 1: Stock recipe first

Follow the upstream README's quick start for v0.3 on these four Sparks. The user's config lives in a private file
(`<CONFIG>`, for example `my-sparks.conf`); never commit it. Let `setup.sh` finish its own smoke and reference checks
on the stock build. Then record a baseline:

```bash
python3 scripts/bench_ink.py --url http://<SPARK1_LAN_IP>:8890 --model <MODEL_ID> --label stock --out runs/stock.json
```

If HTTP is on loopback (the recipe's default), run the benchmark on the first Spark or through an SSH tunnel.

## Step 2: Build the engine

On one machine with Docker (a Spark is fine), from this repo:

```bash
scripts/build-b64.sh --recipe <PATH_TO_INKLING2_SPARKS_CHECKOUT>
```

It runs the recipe's own `build-engine.sh` to produce the stock v0.3 engine tree, checks the tree hash, applies our
patch, and compiles with the same toolchain image and command lines. The result is `build-b64/bin/tensorfold-native`
and `build-b64/bin/tf-inkling2-decode`. Stop if the patch does not apply cleanly or the tree hash differs.

## Step 3: Install

1. `./setup.sh <CONFIG> stop` and confirm the GPUs are idle on all four.
2. On every Spark, in `<ROOT>/bin/`: keep the stock files (rule 9), then copy in the two new binaries.
3. `sha256sum <ROOT>/bin/tensorfold-native <ROOT>/bin/tf-inkling2-decode` on all four; they must match.
4. Append `configs/b64-overrides.conf` to `<CONFIG>`.

## Step 4: Start

`./setup.sh <CONFIG> config start`, then `./setup.sh <CONFIG> status`. All four ranks must be up and `/health` on
rank 0 must report ready. Note the startup time and the number of streams admitted (it should be 8 at 131,072).

## Step 5: Verify

- `GET /v1/models` returns one model; use its id as `<MODEL_ID>`.
- A short chat ("Say OK.") answers sensibly with thinking off and with thinking on.
- A tool call round trip works (`tool_choice: "auto"`), and a structured output (JSON schema) request returns valid
  JSON.
- An image request (a small PNG) is described correctly.
- Expect upstream's token-for-token reference and decode checks to differ from the stock build: build 64 converts
  weights to 8-bit and 4-bit at load. Report the result to the user; do not treat a mismatch there as a failed install
  if every check above passes.

## Step 6: Benchmark

Restart once (rule 3), wait for ready, then:

```bash
python3 scripts/bench_ink.py --url http://<SPARK1_LAN_IP>:8890 --model <MODEL_ID> --label b64 --out runs/b64.json
```

Compare against `docs/results.md`. Within about 5% is normal. More than 10% slower on prompt reading or decode means
something is off: check thermals, that no other process is on the GPUs, the overrides, and the binary hashes.

## Stop and roll back

`./setup.sh <CONFIG> stop`. To go back to stock, copy the kept v0.3 binaries back on all four, remove the build 64
lines from `<CONFIG>`, and start again.

## Changing things

One change at a time, a full stop and start between configs, and a benchmark on a clean boot. Keep a change only if
it is faster and the quality checks still pass. Write down what didn't work; it's as useful as what did.
