#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
dest=$(realpath -m "$1")
mkdir "$dest"
git clone -q https://github.com/danaj/msiqs.git "$dest/source"
git -C "$dest/source" checkout -q --detach 4e0abea785a48b3ab248db438a3eeb2b3dc30dc3
python3 experiments/core5-native/profile.py "$dest/source"
python3 experiments/core5-native/tune.py "$dest/source"
(
  cd "$dest/source"
  gcc -O3 -march=x86-64-v3 -mtune=alderlake -falign-loops=32 -DSIQS_PROGRESS_SECONDS=15 \
    -DPSIQS -DSIQS_HAVE_RF_ATOMICS=1 -pthread -static -o "$dest/msiqs" \
    msiqs.c siqs.c lanczos.c pr32_iter.c tinyecm64.c -lgmp -lm
  cp LICENSE "$dest/LICENSE.msiqs"
  git rev-parse HEAD
  gcc --version
  dpkg-query -W libgmp-dev
  sha256sum "$dest/msiqs"
) | tee "$dest/build.txt"
docker pull "$(PYTHONPATH=src python3 -c 'from cafa_v import IMAGE; print(IMAGE)')"
