#!/bin/bash
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/.."
cache=${1:?usage: check_model.sh CACHE_DIR}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
[ -e "$cache/clip-vit-b16.spleen" ] || uv run --quiet --script tools/convert_weights.py "$cache/clip-vit-b16.spleen"
[ -e "$cache/reference.f32" ] || uv run --quiet --script tools/reference.py embed "$cache" "$cache/images"
blood build spleen.main -o "$work/spleen"
LC_ALL=C "$work/spleen" embed "$cache/clip-vit-b16.spleen" "$work/vectors.f32" "$cache"/images/*
uv run --quiet --script tools/reference.py compare "$cache" "$work/vectors.f32"
