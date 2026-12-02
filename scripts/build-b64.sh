#!/usr/bin/env bash
# build-b64.sh --recipe DIR [--out DIR] [--image TAG]
#
# Builds the build 64 engine: the inkling2-sparks v0.3 engine tree plus patches/0009-build64-prefill-and-decode.patch,
# compiled with the recipe's pinned toolchain image and the same command lines as its scripts/build-engine.sh.
#
#   --recipe DIR  a checkout of https://github.com/swbiggart/inkling2-sparks at tag v0.3
#   --out DIR     where bin/ goes (default ./build-b64)
#   --image TAG   the toolchain image (default the recipe's inkling2-engine-build:zig0.17.0-cuda13.3.1)
#
# Needs git and Docker. No GPU. Takes a while: the first run builds the toolchain image and the stock engine.
set -euo pipefail

here=$(cd "$(dirname "$0")/.." && pwd)
recipe=""; out="${PWD}/build-b64"; image="inkling2-engine-build:zig0.17.0-cuda13.3.1"
while [ $# -gt 0 ]; do
  case $1 in
    --recipe) recipe=$2; shift 2;;
    --out) out=$2; shift 2;;
    --image) image=$2; shift 2;;
    -h|--help) sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'; exit 0;;
    *) echo "unknown option $1" >&2; exit 1;;
  esac
done
[ -n "${recipe}" ] || { echo "--recipe DIR is required" >&2; exit 1; }
recipe=$(cd "${recipe}" && pwd)
patch="${here}/patches/0009-build64-prefill-and-decode.patch"
want_tree=3cc9020679827f14c9f85ca50814932b162b72de

# 1. The stock v0.3 engine tree and toolchain image, built by the recipe's own script.
[ "$(git -C "${recipe}" rev-parse HEAD)" = 3542a8c00888c96dc94aef585ca7cbb5cac9d0c7 ] \
  || { echo "${recipe} is not inkling2-sparks v0.3 (3542a8c)" >&2; exit 1; }
src="${recipe}/build/engine-src"
if [ ! -d "${src}" ] || [ -n "$(git -C "${src}" status --porcelain --untracked-files=no)" ]; then
  [ ! -d "${src}" ] || { echo "${src} has local changes; move it aside first" >&2; exit 1; }
  (cd "${recipe}" && scripts/build-engine.sh)
fi
[ "$(git -C "${src}" rev-parse 'HEAD^{tree}')" = "${want_tree}" ] \
  || { echo "${src}: tree is not the v0.3 engine tree ${want_tree}" >&2; exit 1; }

# 2. A separate worktree with our patch, so the recipe's own checkout stays clean.
work="${out}/engine-src"
rm -rf "${work}"; mkdir -p "${out}/bin"
git -C "${src}" worktree prune
git -C "${src}" worktree add -q --detach "${work}" HEAD
git -C "${work}" apply --check "${patch}"
git -C "${work}" apply "${patch}"
echo "patch applied: $(git -C "${work}" diff --shortstat)"

# 3. The build, with the recipe's toolchain image and command lines.
xg="${recipe}/build/xgrammar"; cache="${recipe}/build/zig-cache"
docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -v "${work}:/src/tf" -v "${xg}:/xg:ro" \
  -v "${cache}:/tmp/.cache/zig" -w /src/tf "${image}" bash -c 'set -euo pipefail
    zig build native tf-inkling2-decode -Doptimize=ReleaseFast \
      -Dtarget=aarch64-linux-gnu.2.28 -Dnvcc=/usr/local/cuda/bin/nvcc -Dsm=121 -Dtp-nvcc=/usr/local/cuda/bin/nvcc \
      --prefix zig-out-arm --summary failures'
cp -p "${work}/zig-out-arm/native/bin/tensorfold-native" "${out}/bin/"
cp -p "${work}/zig-out-arm/bin/tf-inkling2-decode" "${out}/bin/"
(cd "${out}" && sha256sum bin/tensorfold-native bin/tf-inkling2-decode | tee BUILD-INFO)
echo "Copy both files into <ROOT>/bin on all four Sparks (AGENTS.md step 3)."
