# DeepSeek V4.1 Flash 1214 on Strata v0.2.48

1 January 2027 UTC · engine 0.1.100 · Debian 13.8, EPYC 7452, 468.75 GiB RAM available to the container, two RTX 4090 D cards (49,140 MiB each at 250 W), driver 620.70.06. The timing and scoring runs used this one system. Additional checks used a Debian VM and a Windows RTX 5080. AI assisted with the code, tests and report. The contributor confirmed personally reading and understanding every changed line in all five PRs, running the builds, tests and benchmarks on NVIDIA hardware, and verifying the claims. The published logs are from the automated runs.

The unmodified release `0ad1f3d24c201765f14a0946cff9b4547b2c0daf` exited 1 at layer 0 with `IQ2_XS / IQ2_XS / MXFP4`. The mixed loader is needed for this Unsloth UD-IQ3_XXS pack with MXFP8 Engram and DSpark. Each pull request starts from the release. [Combined source `ab344cfd4`](https://github.com/handmade0octopus/Strata/commit/ab344cfd4f7044bf0227582ad049d33e14b6ecf5) has the exact tree used for the combined runs: `9b31c65f615f1bd2169620763af26291bf429a44`. SHA-256 of the combined Linux engine: `880f6f9b708fa5126e63cb4735834b26b9e68c916042fb98f3e2a03153bf5c22`.

| PR | Name | Independent head |
|---|---|---|
| [12989](https://github.com/Niko1221/Strata/pull/12989) | mixed | [`de7874126d45f0c20f2037f82fff18598cc3f337`](https://github.com/handmade0octopus/Strata/commit/de7874126d45f0c20f2037f82fff18598cc3f337) |
| [12990](https://github.com/Niko1221/Strata/pull/12990) | packed | [`95218fe3d76d367be0ad5edf538e6947999fc4e3`](https://github.com/handmade0octopus/Strata/commit/95218fe3d76d367be0ad5edf538e6947999fc4e3) |
| [12991](https://github.com/Niko1221/Strata/pull/12991) | split | [`88e3e9519272194f9ee7b190fa9b93dc18d089e4`](https://github.com/handmade0octopus/Strata/commit/88e3e9519272194f9ee7b190fa9b93dc18d089e4) |
| [12992](https://github.com/Niko1221/Strata/pull/12992) | flow | [`bb91c149f92607d0ad6c8b0ee20827a5551eb16d`](https://github.com/handmade0octopus/Strata/commit/bb91c149f92607d0ad6c8b0ee20827a5551eb16d) |
| [12993](https://github.com/Niko1221/Strata/pull/12993) | parity | [`62241992e00994ad1bd3013e0acb84f7f7aa642f`](https://github.com/handmade0octopus/Strata/commit/62241992e00994ad1bd3013e0acb84f7f7aa642f) |

[Integration checks, platform commands and stock reruns](checks.md)

## What changes between runs

The generation runs all use `ab344cfd4f7044bf0227582ad049d33e14b6ecf5`. **Normal** uses the YOCO prompt planner. It discounts the layers the prompt can skip and placed 11/29 layers on this pair. **Balance** adds `DS4_DECODE_SPLIT=1` to account for every layer during generation, giving 20/20. **Stream** adds `DS4_WINDOW_STREAMING=1` to overlap expert transfers, rank recent slots and draft in pairs. **Packed** also sets `DS4_PACK_WOA=1`, sharing one allocation across eight Q8_0 attention slices per layer. Every generation run uses `DS4_IQ_Q8K=1 DS4_EXACT_LANE=1 DS4_PLAN_SUM=1` for matching CPU and GPU reductions and router-order summation.

The ordering gives each adjacent comparison A/B/B/A order, with other configurations between some pairs. Each row starts a fresh process. Each has 16 requests, temperature zero, 17,393 fresh input tokens and 1,384 output tokens. Six experts, DSpark, four slots with a 1,048,576 context setting, 26 CPU threads, 1,728 MiB configured reserve per GPU, vision off. `--tp 2` falls back to layer splitting because 1,152 is indivisible by the 256-value block size.

| Start | Decode tok/s solo / four | Four wall s / delivered tok/s | 4K first token s / prefill tok/s | 12K first token s / prefill tok/s | Peak RSS GiB / pinned GB | Min free MiB GPU 0 / 1 |
|---|---:|---:|---:|---:|---:|---:|
| normal | 40.561 / 47.738 | 12.142 / 31.63 | 4.928 / 831.2 | 6.352 / 1934.8 | 169.51 / 171.1 | 1291.9 / 1279.9 |
| balance | 49.157 / 57.514 | 10.455 / 36.73 | 5.163 / 793.5 | 7.502 / 1638.2 | 169.99 / 172.0 | 1273.9 / 1291.9 |
| stream | 72.802 / 101.056 | 5.805 / 66.15 | 5.228 / 783.5 | 7.902 / 1555.2 | 221.87 / 227.7 | 1169.9 / 1185.9 |
| packed | 74.639 / 102.861 | 5.651 / 67.95 | 5.215 / 785.6 | 7.855 / 1564.6 | 221.60 / 227.4 | 1187.9 / 1195.9 |
| packed2 | 74.598 / 102.734 | 5.667 / 67.76 | 5.216 / 785.3 | 7.841 / 1567.3 | 221.60 / 227.4 | 1187.9 / 1195.9 |
| stream2 | 74.749 / 102.447 | 5.677 / 67.64 | 5.244 / 781.1 | 7.880 / 1559.6 | 221.87 / 227.7 | 1169.9 / 1185.9 |
| balance2 | 49.326 / 59.121 | 10.021 / 38.32 | 5.134 / 797.8 | 7.470 / 1645.1 | 169.98 / 172.0 | 1273.9 / 1291.9 |
| normal2 | 41.490 / 47.451 | 12.174 / 31.54 | 4.878 / 839.8 | 6.411 / 1916.9 | 169.51 / 171.1 | 1291.9 / 1279.9 |

Decode counts tokens after the last writer gets its first token through the earliest last token, divided by that interval. Four writers each generate 96 tokens; delivered rate is all 384 tokens divided by wall time, including the prompt. Solo generates 192 tokens. First-token time is wall time to the last writer's first token. Prefill is fresh tokens divided by summed prompt durations, which can overlap. The first coding batches are used throughout; repeats are in [timing.json](timing.json).

| Setting | Mean decode tok/s solo / four | Range / mean solo / four | Same replies | Changed request : first divergent token (1-based) |
|---|---:|---:|---:|---|
| normal | 41.025 / 47.595 | 2.27% / 0.60% | 15/16 | 16:1 |
| balance | 49.241 / 58.318 | 0.34% / 2.76% | 15/16 | 16:1 |
| stream | 73.776 / 101.751 | 2.64% / 1.37% | 15/16 | 16:1 |
| packed | 74.619 / 102.797 | 0.05% / 0.12% | 15/16 | 16:1 |

Two starts give a range, with limited information about longer-term variance. Requests 2 and 16 are 4,096- and 12,288-token lookups. Both six-digit codes were correct in order for all 16 lookups. The [timing log](timing.log) includes initial expert placement hashes and prompt streaming counts. The initial hash covers placement at startup; the cache can change afterward. The ordered decode sum does not cover all chunked prompt calculations.

`DS4_LANE_CHECK=1` compares real expert weights on a synthetic input during loading. All nine checks of 20,480 outputs each matched bitwise on every generation start. This is 1,474,560 comparisons over eight loads, including repeated inputs. The error threshold stayed at 10 ppm relative to the largest absolute output for the check.

Every pair differed at token 1 of the 12K response, including normal placement with streaming and packing off. Across all eight starts there were four distinct 12K replies and two distinct 4K replies. The other 14 requests each had one reply across all eight starts. The [initial sample](https://github.com/Niko1221/Strata/blob/v0.2.48/engine/src/dsv41/ds4_main.cpp#L2065-L2074) precedes the answer's draft verification. Prompt streaming uses [virtual slots](https://github.com/Niko1221/Strata/blob/v0.2.48/engine/src/dsv41/ds4_model.cu#L5422-L5425) in its own accumulation order. The data does not isolate which operation first diverged. Within each process, all five coding replies repeated exactly, and plain and speculative generation matched for the first 48 tokens.

In both pairs, packing raised the reported expert buffers from 79.61 to 80.17 GB. Fixed placements increased from 253 to 274, and the number of recent slots seeded from pinned RAM increased from 5,102 to 5,120. The `clocks` entries in [timing.json](timing.json) list sample count and median SM MHz on GPU 0 and GPU 1 during overlapping generation. `replies` contains SHA-256 digests in request order. `lookup_prefixes` includes the digest of every prefix of each lookup.

As a bandwidth check, 40 layers × 6 picks × about 15 MB per pick × 102.8 tok/s gives about 370 GB/s for one read per routed pick across the host and both GPUs. Each GPU has roughly 1,008 GB/s theoretical bandwidth. Reuse, offloading, draft tokens and other weights change actual traffic.

## Fixed input quality check

**Mixed** uses only PR 12989. **All** uses the combined tree with every option above. Each ran twice from a fresh process, in mixed / all / all2 / mixed2 order. This comparison measures all incremental changes together. It cannot apportion the differences between them.

The five `terminal/data/quant_quality/v1` texts were written independently of these runs. The checked-in Qwen token IDs do not fit the DeepSeek vocabulary. We retokenized the texts with the 1214 tokenizer, used the first 1,000 IDs from each and scored all 999 next-token targets in windows of eight. The fixed input digest is `3e8f808347f8db534ecf85243a56ff597c2ade37130b1fe0ad029067f523920b`. No generated answer selects a target.

| Start | Perplexity | Correct next tokens | CPU/CUDA outputs bitwise equal | Worst absolute error / peak (ppm) |
|---|---:|---:|---:|---:|
| mixed | 3.172459 | 3625 / 4,995 | 33,653 / 184,320 | 0.295 |
| all | 3.175757 | 3630 / 4,995 | 184,320 / 184,320 | 0.000 |
| all2 | 3.175757 | 3630 / 4,995 | 184,320 / 184,320 | 0.000 |
| mixed2 | 3.166414 | 3616 / 4,995 | 33,653 / 184,320 | 0.295 |

| Reference → comparison | Identical TSV rows / 4,995 | Top choice agreement | Top-64 KL mean / p99 | Different ordered routes / 199,800 |
|---|---:|---:|---:|---:|
| mixed-mixed2 | 8 | 96.096% | 0.01040476 / 0.09717026 | 121,535 |
| all-all2 | 4,995 | 100.000% | 0 / 0 | 0 |
| mixed-all | 0 | 95.936% | 0.01575544 / 0.1581792 | 128,937 |
| mixed-all2 | 0 | 95.936% | 0.01575544 / 0.1581792 | 128,937 |
| mixed2-all | 0 | 95.836% | 0.01554151 / 0.1567134 | 128,929 |
| mixed2-all2 | 0 | 95.836% | 0.01554151 / 0.1567134 | 128,929 |

The combined build predicted 5 and 14 more next tokens correctly than the two controls. Its perplexity was slightly higher than either control's. These five texts give limited evidence about general quality.

The [results](quality.json) use the release's `quant_quality.py compare` calculation and `force_check.py` functions `load_arm` and `gate_report`. The latter returned **PASS** in the tested direction on native decode scores. Against the mean control, both candidate runs changed the mismatch rate by -0.19 percentage points (90% bootstrap interval [-0.44, 0.04], resampling five texts). The two reverse comparisons returned PASS and INCONCLUSIVE. The [release function](https://github.com/Niko1221/Strata/blob/v0.2.48/terminal/tools/force_check.py#L475-L483) reports these separately. Top-64 KL uses a floor for missing tokens. TSV rows contain log probabilities rounded to six decimals. Each ordered route contains six expert IDs for a single token and layer.

An earlier run completed all four starts, then failed when the analysis account tried to read its temporary metadata. The temporary score files were gone at recovery. The saved digests and routes showed zero changed routes between the two combined starts and 96,891 between the loader-only starts. The tables use the full rerun after fixing the metadata permission. All four combined starts across the two attempts had identical score and route hashes. The earlier attempt is recorded separately under `earlier_attempt`.

The [CLI results](scoring.log) use the unmodified `compare` and `check` commands on native scores. This is an adapted diagnostic. DeepSeek exposes `--score` in place of the general engine's `STRATA_FOLLOW` / `STRATA_LOGPOS` interface. The comparison lacks a 1214 Q8_0 reference and `gen-neutral` continuations. It does not establish a pass on the standard public suites, prompt parity, publisher accuracy or deterministic full-vocabulary logits. We did not run the 454-question paired suite or maintainer Golden-36.

## Reproduce

Use a dedicated Linux host. Run these commands from a fresh checkout of this fork's `validation/dsv41-048` branch, with its history. CUDA 12.8.93, GCC 14.2.0, Ninja, SM89. A private toolkit copy used `noexcept` on four `sinpi`/`cospi` declarations to match Debian's headers. The same release build ID was used for each Linux CUDA executable. See [cuda.log](cuda.log) for the separate CUDA test outputs and [host.log](host.log) for the source checks, CPU tests and build fingerprints. The host-only tests extract the changed C++ loops and mock the scheduler's devices.

```bash
set -euo pipefail
lab=benchmarks/dsv41-048
export CUDA_DEVICE_ORDER=PCI_BUS_ID
python3 "$lab/check_mixed.py"
python3 "$lab/check_split.py"
python3 "$lab/check_flow.py"
build_one() {
    local revision=$1 name=$2
    mkdir "$name"
    git archive "$revision" engine tools/check_no_ggml.py tools/check_no_mmq.py | tar -x -C "$name"
    cmake -S "$name/engine/src/dsv41" -B "$name/build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CUDA_ARCHITECTURES=89 -DSTRATA_BUILD_ID=0ad1f3d24
    cmake --build "$name/build" --target strata-dsv41 ds4_q10_cuda_test ds4_q10_test -j6
    ctest --test-dir "$name/build" -R '^ds4_q10_test$' --output-on-failure
    "$name/build/strata-dsv41" --version
    "$name/build/strata-dsv41" --help
    python3 "$name/tools/check_no_ggml.py" "$name/build/strata-dsv41"
    python3 "$name/tools/check_no_mmq.py" "$name/build/strata-dsv41"
}
build_one de7874126d45f0c20f2037f82fff18598cc3f337 mixed
build_one ab344cfd4f7044bf0227582ad049d33e14b6ecf5 combined
CUDA_VISIBLE_DEVICES=0 mixed/build/ds4_q10_cuda_test
CUDA_VISIBLE_DEVICES=1 DS4_IQ_Q8K=1 mixed/build/ds4_q10_cuda_test
CUDA_VISIBLE_DEVICES=0 combined/build/ds4_q10_cuda_test
CUDA_VISIBLE_DEVICES=1 DS4_IQ_Q8K=1 DS4_WINDOW_STREAMING=1 DS4_EXACT_LANE=1 DS4_PLAN_SUM=1 combined/build/ds4_q10_cuda_test
```

To repeat the remaining independent builds and CUDA tests, use the same shell and function. Run `python3 tools/check_no_ggml.py --sources` in a clean checkout of each revision.

```bash
build_one 0ad1f3d24c201765f14a0946cff9b4547b2c0daf stock
build_one 95218fe3d76d367be0ad5edf538e6947999fc4e3 packed
build_one 88e3e9519272194f9ee7b190fa9b93dc18d089e4 split
build_one bb91c149f92607d0ad6c8b0ee20827a5551eb16d flow
build_one 62241992e00994ad1bd3013e0acb84f7f7aa642f parity
CUDA_VISIBLE_DEVICES=0 stock/build/ds4_q10_cuda_test
CUDA_VISIBLE_DEVICES=0 packed/build/ds4_q10_cuda_test
CUDA_VISIBLE_DEVICES=1 split/build/ds4_q10_cuda_test
CUDA_VISIBLE_DEVICES=0 DS4_WINDOW_STREAMING=1 DS4_IQ_Q8K=1 flow/build/ds4_q10_cuda_test
CUDA_VISIBLE_DEVICES=0 parity/build/ds4_q10_cuda_test
CUDA_VISIBLE_DEVICES=1 DS4_IQ_Q8K=1 DS4_EXACT_LANE=1 DS4_PLAN_SUM=1 parity/build/ds4_q10_cuda_test
```

### Additional host and single-card checks

The separate CPU-only build passed four of five tests on the unmodified release and on each head. The same two vision assertions failed at `ds4_mv_arch_test.cpp:57–58`: the tests expect CPU vision for 12 and 20 GB cards, while `kVisionGpuVramThresholdBytes` is zero. The [host log](host.log) also records 31 passing Python tests on each of the six revisions.

The host test [check_mixed.py](check_mixed.py) compared the extracted format check with the release on 262,144 triples of type codes. CUDA accepted five additional gate/up pairs with MXFP4 down, including both internal encodings for MXFP4. The other four preprocessor branches matched the release on every case. This only checks the format predicate. Tensor validation and hardware execution are separate.

On an RTX 5080 (Windows 11, MSVC 14.38, CUDA 12.8.93, driver 621.47), [check_pack.py](check_pack.py) extracted the loader, allocator and Q8_0 copy path from 12990. It used synthetic tensors with real CUDA allocations and byte comparisons. All ten cases passed, including fallback to eight slices after an injected large-allocation failure. The error was simulated; the GPU was never deliberately exhausted. Reproduce in an x64 developer shell with `nvcc` on PATH: `python benchmarks/dsv41-048/check_pack.py`.

[Windows CTest excerpts](sm120.log) include a separate intermittent `ds4_sm120_wave2_test` failure on the single device. The stock release failed once and passed on rerun. The packed and split builds used a byte-identical test executable and produced different results. Of five further runs on the unchanged combined executable, four passed and one failed at `TpAllReduce`. This also occurs on stock; the cause remains open.

`python benchmarks/dsv41-048/check_guard.py path/to/strata-dsv41.exe` verified nine expected startup errors on the combined MSVC build. It uses minimal synthetic metadata, stopping before weight loading. The controls reach the geometry check. Unsupported option combinations fail earlier. This checks how the loader handles options; the matched arithmetic itself was tested on SM89 with GCC.

### Timing and scoring

Set `PACK` to the prepared 1214 pack directory with `ds4.txt`, `tensors.txt`, `engram.bin` and `expert-profile.bin`. The `model_dir` entry must resolve to the original shards from a temporary directory. Set `TOKENIZER` to `tokenizer.json` (SHA-256 `c90dfa01249db1be4245780a052ede752e1361c612ac6d08e2bdada7d599476b`). Use Python 3.10+ with `tokenizers` 0.23.3. Allow enough RAM and memlock for about 228 GB pinned. The original profile SHA-256 was `c8afad2d04af5cb6557b67b3a07ca8c8b53e0723754f76b299500e323f49c7ab`. Model files and profile are not distributed here. A different profile can change placement and speed.

```bash
export PACK TOKENIZER
export ENGINE="$PWD/combined/build/strata-dsv41"
for mode in normal balance stream packed packed stream balance normal; do
    bash "$lab/replay.sh" "$mode"
done
for f in tokenizer.json ids.json all.json all2.json; do
    test ! -e "$f" && test ! -L "$f" || exit 1
done
ln -s "$(realpath "$TOKENIZER")" tokenizer.json
python3 "$lab/make_ids.py"
for mode in mixed all all2 mixed2; do
    case "$mode" in mixed*) bin=mixed ;; *) bin=combined ;; esac
    ENGINE="$PWD/$bin/build/strata-dsv41" bash "$lab/replay.sh" "$mode"
done
python3 "$lab/analyze.py"
python3 "$lab/compare_routes.py"
python3 terminal/tools/quant_quality.py compare mixed.tsv mixed2.tsv all.tsv all2.tsv
python3 terminal/tools/quant_quality.py compare all.tsv all2.tsv
rc=0
for k in all all2; do
    python3 terminal/tools/force_check.py check --stock mixed.tsv mixed2.tsv --cand "$k.tsv" --json "$k.json" \
        || rc=$?
done
test "$rc" = 0
```

The compact replay uses the same arguments, flags and synthetic requests. The recording harness used a separate stdout reader, sampled clocks and free VRAM, verified retrieval and collected prefix digests. `replay.sh` takes copies of the pack metadata and uses the read-only profile. Its commands do not switch the service or reserve GPUs. Run each mode with both devices free.
