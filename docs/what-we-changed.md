# What we changed, and what didn't work

Build 64 is the 64th engine build in a two-day push (Dec 1 and 2, 2026), each one a small change measured on a clean
boot of all four Sparks and kept only if it was faster and still passed the quality bar (125 or more of the 131 API
checks). The figures below are from those single runs, as recorded at the time; the README's headline numbers come
from the later, controlled Dec 2 rerun. Where a change is described as producing identical output, that was checked
by comparing outputs against the previous build, not proven.

The whole series is one patch, [patches/0009-build64-prefill-and-decode.patch](../patches/0009-build64-prefill-and-decode.patch):
24 files, about 4,000 lines added, against the inkling2-sparks v0.3 engine tree.

## Starting point (stock v0.3, our launch settings)

One user: 43.5 prose, 62.3 code tok/s. Prefill 2,002 / 1,910 / 1,461 tok/s at 4K / 32K / 128K. 125/131 API checks.

## The changes that stuck, in order

| Build | Change | Effect at that step |
|---|---|---|
| 1 | Prompt chunks of 8,192 rows; in-place tensor-core steps in the expert kernel; `-O3`; first BF16 FlashAttention | +13% 4K, +9% 128K |
| 2 | **Load-time MXFP8 for attention, dense weights and output head; NVFP4 for expert layers 40 to 47** | prose 44.3 to 52.0, code 64.1 to 78.6; freed about 16 GiB per Spark, 8 full 128K streams |
| 3 | Fewer accumulator registers in the expert tiles | two-user code 84.4 to 104.9 total |
| 4 | **Tensor-core router** (21.4 to 5.8 ms per layer) | 32K 2,106 to 2,590; 128K 1,618 to 1,962 |
| 5 | 64-row warp-local FlashAttention | 128K 1,962 to 2,410; 3/3 recall |
| 6 | MXFP8 prompt tile; drafter output head in MXFP8; drafter attention in FP8 (`DSPARK_FP8=all`) | 126/131; two-user code 105.3 to 119.4 total |
| 7 | **Prompt chunks of 16,384 rows** | one-user code 87.7 |
| 9 | Fused projection in prefill; exact BF16 router kept | 32K 2,902; 128K 2,542 |
| 11, 12, 14 | Vade's batched multi-user drafting, then exact suffix-lookup drafting | eight-user code 128.6 to 140.5 total |
| 16 | Early draft abort off (`ABORT_BELOW=0`); exact 8-token suffix | one-user code back to 86.6 |
| 17 | Native SM121 FP8 matrix multiply for the dense projections in prefill | 4K 2,695; 128K 2,553 |
| 18, 19 | Drafter's head and five layers captured as CUDA graphs | one-user code 89.5; 127/131 |
| 21 | Native SM121 MXFP8 128x128 prompt GEMM; more drafter graphs | 4K 2,753; 32K 3,056; 128K 2,656 |
| 22, 24, 25 | Smaller shared-memory expert tile (3 blocks per SM); pre-quantized prompt GEMM | 32K 3,225; 128K 2,909 |
| 26 | **BF16 all-reduce for prefill attention exchange** (4x less RoCE traffic than FP32) | 128K 45.8 s to 42.2 s; AIME 27/30 at 8 users |
| 27, 28 | 128-row FlashAttention; 128x128 expert tile | 32K 3,476; 128K 3,138 |
| 29 | Hardware FP4 conversion instructions in the quantizers | 128K 3,221 |
| 30 | **Removed the 402 MiB-per-layer relative-position bias table** (computed on the fly) | 32K 3,861; 128K 3,459; two-user code 61.5 per user |
| 31, 32, 37, 38 | Fused kernels that stop writing intermediate FP32 results to memory | 32K 4,346; 128K 3,869 |
| 38 | Exchange split 10/16 + 6/16 (`XOVERLAP_SPLIT=10`) | 32K 4,441; 128K 3,899 |
| 42, 43 | MXFP8 for the expert output exchange; aligned buffers; drafter fold weights in MXFP8 | 32K 4,697; 128K 4,129 |
| 44 | BF16 partial sums; inline scale computation; single-pass FP4 activation quantization | one-user code 100.7 on the older test (95.7 on the Dec 2 test) |
| 46, 47 | FP8 score math in attention; strided views instead of a split copy | 128K 4,386 |
| 48 | Quantization fused into the attention input kernel | **32K 5,031**, first time over 5,000 |
| 51 | MXFP8 attention output epilogue | 32K 5,095; 128K 4,535 |
| 52 | **Expert-split overlap** of expert math with the exchange, with no duplicate weight reads | 128K 4,744 |
| 55 | GQA-grouped, reverse-causal attention grid | 128K 4,805 |
| 58, 59 | Three-way expert-split overlap; restored 2 blocks per SM | 32K 5,442; 128K 4,824 |
| 60 | Full-FP8 attention value multiply with no transpose | 32K 5,497; 128K 4,945 |
| 61 | Two-half overlap for the second expert stage | 32K 5,534; 128K 4,972 |
| 64 | Coalesced 6 KiB shared-memory bias slice; softmax scale fused | 32K 5,601; 128K 5,014 (single run) |

## What didn't work

| Build | Idea | What happened |
|---|---|---|
| Trial 1 | Drafter all in FP8 on the stock engine, shared cut off, bigger mailbox, 8 NCCL channels | Slower; hurt draft acceptance. (FP8 drafter attention later worked once build 6's kernels were in.) |
| 8 | MXFP8 router | Empty answer on the sanity check |
| 10 | 3-stage async copy expert tile (72 KiB) | Only one block per SM; slower |
| 15 | MXFP8 drafter fold weights (first try) | 127/131, but one-user code fell; reverted in 16, a cleaner version kept in 43 |
| 20 | Two-half expert overlap that read the weights twice | The extra reads cancelled the gain |
| 22 | Fast approximate `tanh` in the activation | 2 extra API failures |
| 23 | Async K/V copies in the 64-row attention | 124/131 |
| 33 | Fused convolution into the MLP input kernel | Four times the reads per block; slower |
| 34, 35 | 3-stage 49.5 KiB prompt GEMM | One block per SM; slower |
| 39 | 32-key attention tiles | Twice the barriers; slower |
| 40 | FP8 attention without prefetch | Stalled loop; slower |
| 41 | Atomic adds to merge expert outputs | Cache contention; slower at 4K and 32K |
| 45 | 8-wide vector convolution and fold kernels | Register pressure; slower |
| 49, 50 | Full FP8 value multiply (first try) | Slower until a lost optimization was found and restored in 51 |
| 53 | Two-half second-stage overlap plus a fused MLP input | Mixed; the cleaner build 52 was kept |
| 54 | Two-blocks-per-SM global attention kernel | Register spills; 128K slower |
| 56 | Register-only normalization scales | 124/131 |
| 57 | Direct shared-memory weight load in the prompt GEMM | Bank conflicts; slower |
| 58 sweep | Exchange split 12; 2 or 8 NCCL channels | All slower than split 10 with 4 channels |
| 62 | Double-buffered FP8 attention shared memory | Slightly slower (L1 pressure) |
| 63 | 64-row convolution stride in prompts | Slightly slower (L2) |

## What we did not try

- A drafter trained on code. Our byte-count analysis says this, or lower-precision dense weights, is the most likely
  route past 100 tok/s one-user code. That is an estimate, not a measurement.
- Anything below 4-bit, expert pruning, or relaxed draft acceptance. We wanted the model's own quality, not a lossy
  speedup.
