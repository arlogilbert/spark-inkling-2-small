# Patches

| File | What |
|---|---|
| `0009-build64-prefill-and-decode.patch` | Every engine change in build 64, as one unified diff |

It applies with `git apply` to the TensorFold engine tree that inkling2-sparks v0.3 builds: upstream TensorFold
`223da7659b2f1ec7a6fe666cb064d839382d6fce` with the recipe's patches 0001 to 0008, tree
`3cc9020679827f14c9f85ca50814932b162b72de` (the recipe's `patches/APPLIED_TREE`). We numbered it 0009 because it
goes after those eight. [scripts/build-b64.sh](../scripts/build-b64.sh) applies and builds it.

It touches 24 files under `zig/` (Inkling 2 family runner, CUDA kernels, the MXFP8 matrix multiply and the TP group).
New behaviour that can be switched off for comparison, all on by default: `TF_INK2_ATTN_FP8`, `TF_INK2_HEAD_FP8`,
`TF_INK2_EXPERTS_NVFP4_ALL`, `TF_INK2_FLASH64`, `TF_INK2_DSPARK_GRAPH`, `TF_INK2_SUFFIX` (set to `0` to disable).

The modified files are Apache-2.0, from TensorFold and inkling2-sparks; see [NOTICE](../NOTICE).
