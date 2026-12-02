#!/usr/bin/env python3
"""Benchmark an OpenAI-compatible Inkling 2 Small endpoint the way the Dec 2 build 64 results were measured.

Usage:
  python3 scripts/bench_ink.py --url http://<SPARK1_LAN_IP>:8890 --model <MODEL_ID> --label mine --out runs/mine.json

Runs, in order: one-user decode on three code and three prose prompts (median), prompt reading at 4K, 32K and 128K
(one run each), five repeats of one prompt per kind at one user, two and eight users at once, a 108K needle and a
128K recall test at three positions. Temperature 0, thinking off, 512 output tokens with ignore_eos. Python 3 only.

Restart the model before each run and never run this while files are being copied to any Spark.
"""
import argparse
import concurrent.futures as cf
import json
import statistics
import time
import urllib.request
from pathlib import Path

FIXED_TS = 20261202  # fixed tag so every run sends byte-identical prompts

PROSE_BASE = (
    "Write a detailed, well-structured technical essay explaining how modern high-speed lossless Ethernet fabrics "
    "use Priority Flow Control (PFC) and Explicit Congestion Notification (ECN) to prevent packet drops during "
    "all-reduce collectives across multi-node GPU clusters. Cover switch buffer watermarks, pause frames, "
    "head-of-line blocking, and practical tuning trade-offs."
)
CODE_BASE = (
    "Write a complete, production-quality Python implementation of a lock-free ring-buffer job scheduler and "
    "asynchronous worker pool with priority queues, exponential backoff retries, circuit breaking, Prometheus-style "
    "metrics, and comprehensive docstrings and type annotations. Output clean Python code."
)
DET_CODE_PROMPTS = [
    "Write a complete, production-quality Python implementation of a lock-free ring-buffer job scheduler and "
    "asynchronous worker pool with priority queues, exponential backoff retries, circuit breaking, and type "
    "annotations. Output clean Python code.",
    "Implement a complete in-memory B+ tree index in Python supporting insert, delete, point lookup, range scan, and "
    "node split/merge with full type annotations and docstrings. Output clean Python code.",
    "Write a complete Python asyncio HTTP/1.1 reverse proxy with connection pooling, health checks, round-robin load "
    "balancing, timeouts, and structured logging. Output clean Python code.",
]
DET_PROSE_PROMPTS = [
    "Write a detailed, well-structured technical essay explaining how modern lossless Ethernet fabrics use Priority "
    "Flow Control (PFC) and Explicit Congestion Notification (ECN) to prevent packet drops during all-reduce "
    "collectives across multi-node GPU clusters.",
    "Explain in technical depth how modern NVMe SSDs implement wear leveling, garbage collection, write amplification "
    "reduction, and FTL mapping tables, and how these interact with Linux io_uring.",
    "Write a thorough engineering analysis of how speculative decoding with multi-token prediction heads trades off "
    "memory bandwidth, expert union fan-out, and draft verification latency on unified-memory accelerators.",
]


def stream_chat(base, model, prompt, max_tokens, ignore_eos=False, timeout=600):
    """One streaming chat request. Returns timings and token counts (content is kept for recall checks)."""
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": 0.0,
        "stream": True,
        "stream_options": {"include_usage": True},
        "chat_template_kwargs": {"enable_thinking": False},
    }
    if ignore_eos:
        body["ignore_eos"] = True
    req = urllib.request.Request(f"{base}/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    ttft = None
    content, reasoning, usage, finish = [], [], {}, None
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        for raw in resp:
            line = raw.decode("utf-8", errors="replace").strip()
            if not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            if payload == "[DONE]":
                break
            obj = json.loads(payload)
            usage = obj.get("usage") or usage
            for ch in obj.get("choices") or []:
                finish = ch.get("finish_reason") or finish
                d = ch.get("delta") or {}
                c = d.get("content") or ""
                r = d.get("reasoning_content") or d.get("reasoning") or ""
                if (c or r) and ttft is None:
                    ttft = time.perf_counter() - t0
                content.append(c)
                reasoning.append(r)
    wall = time.perf_counter() - t0
    ttft = wall if ttft is None else ttft
    ctok = int(usage.get("completion_tokens", 0))
    return {
        "prompt_tokens": int(usage.get("prompt_tokens", 0)),
        "cached_tokens": int((usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0)),
        "completion_tokens": ctok,
        "reasoning_tokens": int((usage.get("completion_tokens_details") or {}).get("reasoning_tokens", 0)),
        "ttft_s": round(ttft, 4),
        "wall_s": round(wall, 4),
        "tok_s_wall": round(ctok / max(1e-6, wall), 2),
        # decode rate excludes the first token, which arrives at ttft
        "tok_s_decode": round((ctok - 1) / max(1e-6, wall - ttft), 2) if ctok > 1 else 0.0,
        "finish_reason": finish,
        "content": "".join(content),
        "reasoning_chars": len("".join(reasoning)),
    }


def strip(r):
    r = dict(r)
    r.pop("content", None)
    return r


def filler(tag, n_lines, needle_at=None, needle=None):
    lines = []
    for i in range(n_lines):
        if needle_at is not None and i == needle_at:
            lines.append(needle)
        lines.append(f"[{tag}-row-{i:06d}] Telemetry log entry for sensor cluster {i % 97:02d} status=NOMINAL "
                     f"checksum={(i * 2654435761) & 0xFFFFFF:06x} temp={24 + (i % 15)}C.")
    return "\n".join(lines)


def det_decode(base, model):
    out = {}
    for name, prompts in (("prose", DET_PROSE_PROMPTS), ("code", DET_CODE_PROMPTS)):
        runs = [strip(stream_chat(base, model, p, 512, ignore_eos=True)) for p in prompts]
        per = [r["tok_s_decode"] for r in runs]
        out[name] = {"decode_median": round(statistics.median(per), 2), "per_prompt": per, "runs": runs}
        print(f"one-user decode {name}: median {out[name]['decode_median']} tok/s {per}", flush=True)
    return out


def prefill(base, model):
    out = {}
    for target in (4096, 32768, 128000):
        if target == 128000:
            time.sleep(12)
        tag = f"PF{FIXED_TS}_{target}_0"
        n_lines = max(10, int((127500 if target == 128000 else target) / 42.8))  # ~42.8 tokens a line
        prompt = f"Archive {tag}:\n{filler(tag, n_lines)}\nReply with OK."
        r = strip(stream_chat(base, model, prompt, 8))
        r["prefill_tok_s"] = round(r["prompt_tokens"] / max(1e-6, r["ttft_s"]), 1)
        out[str(target)] = r
        print(f"prefill {target}: {r['prefill_tok_s']} tok/s, {r['prompt_tokens']} tokens, ttft {r['ttft_s']} s, "
              f"cached {r['cached_tokens']}", flush=True)
    return out


def c1(base, model, repeats=5):
    out = {}
    for name, prompt in (("prose", PROSE_BASE), ("code", CODE_BASE)):
        runs = []
        for i in range(repeats):
            p = f"[Run {FIXED_TS} | C1 {name} | Rep {i + 1} | Nonce {FIXED_TS * 13 + i * 991}]\n\n{prompt}"
            runs.append(strip(stream_chat(base, model, p, 512, ignore_eos=True)))
        out[name] = {
            "decode_median": round(statistics.median(r["tok_s_decode"] for r in runs), 2),
            "wall_median": round(statistics.median(r["tok_s_wall"] for r in runs), 2),
            "ttft_median_s": round(statistics.median(r["ttft_s"] for r in runs), 4),
            "runs": runs,
        }
        print(f"C1 {name} x{repeats}: decode median {out[name]['decode_median']} tok/s", flush=True)
    return out


def concurrent(base, model, n):
    out = {}
    for name, prompt in (("prose", PROSE_BASE), ("code", CODE_BASE)):
        prompts = [f"[Run {FIXED_TS} | C{n} {name} | Stream {i + 1} | Nonce {FIXED_TS * 19 + i * 997}]\n\n{prompt}"
                   for i in range(n)]
        t0 = time.perf_counter()
        with cf.ThreadPoolExecutor(max_workers=n) as ex:
            results = [strip(r) for r in ex.map(lambda p: stream_chat(base, model, p, 512, True), prompts)]
        wall = time.perf_counter() - t0
        per = [r["tok_s_wall"] for r in results]
        out[name] = {
            "users": n,
            "total_tok_s": round(sum(r["completion_tokens"] for r in results) / max(1e-6, wall), 2),
            "per_user_median": round(statistics.median(per), 2),
            "per_user_min": round(min(per), 2),
            "per_user_max": round(max(per), 2),
            "ttft_median_s": round(statistics.median(r["ttft_s"] for r in results), 4),
            "streams": results,
        }
        print(f"C{n} {name}: total {out[name]['total_tok_s']} tok/s, per user {out[name]['per_user_median']}",
              flush=True)
    return out


def needle(base, model, tag, n_lines, frac, code):
    time.sleep(12)
    text = filler(tag, n_lines, int(n_lines * frac),
                  f"ARCHIVAL_RECORD_KEY: The verified passkey for vault {tag} is {code}.")
    prompt = (f"Read the following telemetry archive for vault {tag} carefully.\n\n{text}\n\n"
              f"Question: What is the exact verified passkey for vault {tag}? "
              "Reply with ONLY the exact passkey string and nothing else.")
    r = stream_chat(base, model, prompt, 64)
    reply = r["content"].strip()
    row = strip(r)
    row.update(expected=code, reply=reply[:200], passed=code in reply,
               prefill_tok_s=round(r["prompt_tokens"] / max(1e-6, r["ttft_s"]), 1))
    print(f"needle {tag}: {'pass' if row['passed'] else 'FAIL'} ({row['prompt_tokens']} tokens, "
          f"cached {row['cached_tokens']})", flush=True)
    return row


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", required=True, help="base URL without /v1, e.g. http://<SPARK1_LAN_IP>:8890")
    ap.add_argument("--model", required=True, help="model id from GET /v1/models")
    ap.add_argument("--label", default="run")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    base = a.url.rstrip("/").removesuffix("/v1")

    print("sanity:", repr(stream_chat(base, a.model, "Say OK.", 8)["content"]), flush=True)
    out = {"label": a.label, "fixed_ts": FIXED_TS, "model": a.model,
           "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    out["one_user_decode"] = det_decode(base, a.model)
    out["prefill"] = prefill(base, a.model)
    out["c1"] = c1(base, a.model)
    out["c2"] = concurrent(base, a.model, 2)
    out["c8"] = concurrent(base, a.model, 8)
    out["needle_108k"] = needle(base, a.model, f"N{FIXED_TS}_108K", 2875, 0.5, "OMEGA-7492-SPARK")
    rec = [needle(base, a.model, f"R{FIXED_TS}_{pos.upper()}", 2960, frac, code)
           for pos, frac, code in (("beginning", 0.10, "COBALT-8419-ORION"),
                                   ("middle", 0.50, "AMBER-5293-LYRA"),
                                   ("end", 0.90, "EMERALD-3746-VEGA"))]
    out["recall_128k"] = {"passed": sum(r["passed"] for r in rec), "total": 3, "cases": rec}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, indent=2) + "\n")
    print("saved", a.out)


if __name__ == "__main__":
    main()
