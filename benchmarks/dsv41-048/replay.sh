#!/usr/bin/env bash
# Run on a dedicated two-GPU machine. This script never manages services.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
case "${1:-}" in
  normal|balance|stream|packed|mixed|mixed2|all|all2) mode=$1 ;;
  *) echo "usage: bash $0 normal|balance|stream|packed|mixed|mixed2|all|all2" >&2; exit 2 ;;
esac
: "${PACK:?set PACK to the 1214 pack metadata directory}"
: "${TOKENIZER:?set TOKENIZER to the 1214 tokenizer.json}"
: "${ENGINE:?set ENGINE to the matching strata-dsv41 executable}"
test -x "$ENGINE"
exe=$(realpath "$ENGINE")
tok=$(realpath "$TOKENIZER")
out=$PWD
tmp=$(mktemp -d)
trap 'rm -f "$tmp"/{ds4.txt,tensors.txt,engram.bin,expert-profile.bin,tokenizer.json,ids.json,routes.bin,scores.tsv,scores.tsv.seg.json}; rmdir "$tmp" || echo "Additional files in $tmp" >&2' EXIT
cp "$PACK"/{ds4.txt,tensors.txt,engram.bin,expert-profile.bin} "$tmp/"
ln -s "$tok" "$tmp/tokenizer.json"
cd "$tmp"
echo "c8afad2d04af5cb6557b67b3a07ca8c8b53e0723754f76b299500e323f49c7ab  expert-profile.bin" | sha256sum -c - || echo 'Profile differs; report your own hash.' >&2
envs=(CUDA_VISIBLE_DEVICES=0,1 CUDA_DEVICE_ORDER=PCI_BUS_ID STRATA_DS4_REUSE=0 STRATA_DS4_SLOT_KEEP=0 DS4_PLACE_HASH=1 DS4_LANE_CHECK=1 DS4_IQ_Q8K=1 DS4_CHUNK=4096 DS4_COPY_PIN=1 DS4_FLOW_STATS=1 DS4_FLOW_TP=1 DS4_COPY_NUMA=1 DS4_SETTLE_MS=0 DS4_RECENT_STATS=1 DS4_RECENT=128 DS4_RECENT_FILLS=3 DS4_ASYNC_T=16 DS4_HEAD_PER=16 DS4_STREAM_SLOTS=4 DS4_AHEAD=0 DS4_SETTLE_IDLE_MS=0)
args=(--pack . --profile-readonly --gpus 0,1 --max-context 1048576 --parallel 4 --reserve-mib 1728 --experts 6 --vision off --dspark on --cpu-threads 26 --tp 2)
if [[ $mode == mixed* || $mode == all* ]]; then
    test -s "$out/ids.json"
    for suffix in tsv tsv.seg.json tsv.meta.json routes.bin; do
        test ! -e "$out/$mode.$suffix" && test ! -L "$out/$mode.$suffix" || exit 1
    done
    cp "$out/ids.json" .
    envs+=(DS4_TRACE=routes.bin STRATA_VHEAD_BITPLANE=0)
    if [[ $mode == all* ]]; then envs+=(DS4_DECODE_SPLIT=1 DS4_WINDOW_STREAMING=1 DS4_PACK_WOA=1 DS4_EXACT_LANE=1 DS4_PLAN_SUM=1); fi
    env -i PATH="$PATH" HOME="$tmp" "${envs[@]}" "$exe" "${args[@]}" --score ids.json --score-out scores.tsv --window 8
    sha256sum scores.tsv routes.bin
    cp scores.tsv "$out/$mode.tsv"
    cp scores.tsv.seg.json "$out/$mode.tsv.seg.json"
    cp routes.bin "$out/$mode.routes.bin"
else
    if [[ $mode != normal ]]; then envs+=(DS4_DECODE_SPLIT=1); fi
    if [[ $mode == stream || $mode == packed ]]; then envs+=(DS4_WINDOW_STREAMING=1); fi
    if [[ $mode == packed ]]; then envs+=(DS4_PACK_WOA=1); fi
    env -i PATH="$PATH" HOME="$tmp" "${envs[@]}" DS4_EXACT_LANE=1 DS4_PLAN_SUM=1 \
        python3 "$here/bench.py" "$exe" --serve "${args[@]}"
fi
