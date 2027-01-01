# Integration checks on Strata v0.2.48

1 January 2027 UTC. An agent ran these checks. The [combined tree](https://github.com/handmade0octopus/Strata/commit/ab344cfd4f7044bf0227582ad049d33e14b6ecf5) (`ab344cfd4f7044bf0227582ad049d33e14b6ecf5`) differs from [the release](https://github.com/Niko1221/Strata/commit/0ad1f3d24c201765f14a0946cff9b4547b2c0daf) (`0ad1f3d24c201765f14a0946cff9b4547b2c0daf`) only under `engine/src/dsv41` and `engine/tests/dsv41`. See the [five independent heads and GPU results](README.md).

**The combined CPU preset passed 304 tests and skipped five. The full check did not pass.** Among 69 distinct failing Python test IDs, 66 failed and one errored again on the unchanged release. Two passed in isolation on both revisions. The server hang also reproduced on stock. The full desktop suite timed out. The results describe this environment and do not rule out other regressions.

## Debian integration run

`python tools/check --jobs 6 --scratch "$HOME/scratch" --keep --json "$HOME/check.json"` on Debian 13, Python 3.12.14, Node 24.24.0. The job reached its 48 min 20 s limit. Its JUnit files covered the CPU preset and 7,000 named Python tests. From `terminal`, `python -m pytest -q -p no:cacheprovider --collect-only --ignore=tests/snapshot tests` identified 716 missing cases. Running those IDs in four clean checkouts covered all 7,716 distinct cases. Other steps used separate `--jobs 2 --only` runs for `py-serve --shard I/3` (I = 1, 2, 3), `py-tools`, `host-typecheck,host-test,host-build` and `py-optional,snapshot,docs,app-gate`. The first `snapshot` invocation timed out after 903 seconds. The table uses its repeat: collect `python -m pytest -q --collect-only tests/snapshot` in `terminal`, then run `python -m pytest -q -p no:cacheprovider -o junit_family=xunit2` on every seventh ID in each of seven isolated copies, covering the full collection.

| Step | Status | Passed | Failed | Skipped | Also in release CI | Failed again on stock / rerun |
|---|---|---:|---:|---:|---:|---:|
| cmake-cpu | passed | 304 | 0 | 5 | — | — |
| py-tests | failed | 7591 | 39 | 86 | 39 | 38 / 39 |
| py-optional | not run | — | — | — | — | — |
| snapshot | failed | 79 | 1 | 0 | — | 1 / 1 |
| docs | passed | 7 | 0 | 0 | — | — |
| app-gate | passed | 7 | 0 | 0 | — | — |
| host-typecheck | passed | — | — | — | — | — |
| host-test | failed (timeout) | — | — | — | — | — |
| host-build | passed | — | — | — | — | — |
| py-tools | failed | 3101 | 25 | 32 | 25 | 23 / 23 |
| py-serve | failed (timeout) | 3855 | 6 | 97 | 4 | 5 / 6 |

Counts use named JUnit test cases, grouping subtests under their parent. The CI column counts matching failures in [the unmodified release's Linux CI](https://github.com/Niko1221/Strata/actions/runs/52969143201), which prints up to 40 per job. The final column counts distinct failed test IDs rerun with `python -m pytest` on a clean checkout of `0ad1f3d24`. Duplicate teardown entries count once there. Matching IDs alone do not prove identical causes.

* `py-serve` shard 3 timed out with 40 cases left. On both revisions 39 passed in isolation. The last case timed out again after 23 s: [`RunningReader` supplies a non-reentrant lock](https://github.com/Niko1221/Strata/blob/v0.2.48/terminal/serve/test_vision_workdir.py#L100). Both stacks stopped at `server.py:5266` in `restart`, called under the lock at `encode:5498`. The table excludes the interrupted unnamed row and the timeout.
* Two failures passed on both revisions in isolation: HIP build selection (`test_only_one_build_installed_is_unchanged`) and queue timing (`test_queue_wait_and_loading_are_attributed_separately`). The `nv_12gb_streaming__iq3_s` snapshot failed again on the release.
* The first host job hit its 3.4 GiB memory limit. With 8 GiB, `host-test` reached its 30-minute limit with incomplete XML. All four failures printed before timeout also appear in release CI. In `app/host`, `node --test --test-concurrency=3 --test-timeout=60000 --test-reporter=junit $(grep -Eil 'dsv41|ds4_|deepseek-v4' tests/*.test.mjs)` reproduces the selection of 17 files. Both revisions passed 279 tests and failed the same PNG test: `expected built strata-cards binary, got: null`. The VM lacks Rust and the helper.
* CPU skips: `io_priority_test`, `expert_multi_test`, `expert_parity`, `pool_test`, `act_avx512_verify`. The VM lacked PyTorch, the DFlash2 lab files and GPU toolkits. The general engine GPU builds and full macOS and Windows app suites were outside this run.

## Separate engine checks

The CUDA build's single host test passed on all seven revisions. A separate CPU-only build has five CTests. On stock and each independent head, four passed and `ds4_mv_arch_test` failed the two vision placement assertions. See the [source checks and CPU log](host.log), [CUDA output](cuda.log) and [Windows results](sm120.log).

Run the following from the root of each clean source revision on Debian 13 with GCC 14.2, CMake 3.31.6 and Ninja. The isolated Python environment used Python 3.12.14, pytest 9.1.1 and the release requirements. The same six Python files passed all 31 tests on the release and on every independent head.

```bash
python -m pip install --only-binary=:all: -r terminal/requirements.txt -r terminal/requirements-dev.txt
python tools/check_no_ggml.py --sources
python -m pytest -q --disable-warnings --tb=short terminal/tests/terminal/test_dsv41_describe_pictures.py terminal/tests/terminal/test_dsv41_family.py terminal/tests/terminal/test_feed_carry_dsv41.py terminal/tests/terminal/test_retired_deepseek.py terminal/tools/test_force_check_neutral.py terminal/tools/test_quant_quality_args.py
cmake -S engine/src/dsv41 -B cpu -G Ninja -DSTRATA_ENABLE_CUDA=OFF -DCMAKE_BUILD_TYPE=Release
cmake --build cpu -j 6
ctest --test-dir cpu --output-on-failure
```

## Other platforms

**Windows execution.** Windows 11 Pro build 26300, RTX 5080 (16,303 MiB), driver 621.47, CUDA 12.8.93, MSVC 14.38, Ninja. In an x64 developer shell, `src` contains the revision's `engine` tree. Set `BUILD_ID` to the first nine characters of that commit. All seven builds passed Q10 and SM120. Wave 2 intermittently failed `TpAllReduce` with both ranks on GPU 0. The [test log](sm120.log) shows the repeat after the first stock failure. Split and streaming failed this check; mixed, packing, ordered arithmetic and the combined build passed. The same combined executable failed one of five further runs.

```bat
set CUDA_DEVICE_ORDER=PCI_BUS_ID
set CUDA_VISIBLE_DEVICES=0
cmake -S src/engine/src/dsv41 -B b -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CUDA_ARCHITECTURES=120 -DSTRATA_BUILD_ID=%BUILD_ID%
cmake --build b -j 4 --target strata-dsv41 ds4_q10_cuda_test ds4_sm120_test ds4_sm120_wave2_test
b\strata-dsv41.exe --version
ctest --test-dir b -V -R "^ds4_(q10_cuda|sm120|sm120_wave2)_test$"
```

Additional Q10 invocations used `b\ds4_q10_cuda_test.exe` with `DS4_IQ_Q8K=1` on the mixed loader, plus `DS4_WINDOW_STREAMING=1` on the streaming and combined builds. All three passed. The matched CPU arithmetic requires GCC and SM89 and ran on Linux.

**Compile and link only.** The release and all five independent heads built on [HIP gfx1100](https://github.com/handmade0octopus/Strata/actions/runs/53135685642/job/164541871552) (ROCm 7.2.4, including `ds4_q10_hip_test`), [SYCL SPIR-V](https://github.com/handmade0octopus/Strata/actions/runs/53135685642/job/164541871347) (oneAPI 2026.1.1) and [Metal](https://github.com/handmade0octopus/Strata/actions/runs/53139268626/job/164553063135) (macOS 26, metal-cpp 26). [Commands](https://github.com/handmade0octopus/Strata/blob/55d1dfb709b875e1b4c88486f58cc256eabb9c1e/.github/workflows/dsv41-backends.yml). GitHub cancelled the first Metal job before assigning a runner. The Metal-only retry passed. AMD, Intel and Apple GPU execution remains untested.

## Hardware tests requested

**Unrun on HIP, SYCL and Metal.** Each PR modifies `ds4_model.cu`. The [CUDA and HIP](https://github.com/Niko1221/Strata/blob/0ad1f3d24c201765f14a0946cff9b4547b2c0daf/engine/src/dsv41/CMakeLists.txt#L236-L246), [SYCL](https://github.com/Niko1221/Strata/blob/0ad1f3d24c201765f14a0946cff9b4547b2c0daf/engine/src/dsv41/sycl/CMakeLists.txt#L224-L237) and [Metal](https://github.com/Niko1221/Strata/blob/0ad1f3d24c201765f14a0946cff9b4547b2c0daf/engine/metal/CMakeLists.txt#L418-L425) builds share that file. Several options are CUDA-only, but the common loader, planner and scheduler still need regression checks on the other devices. [Strata requests drafts until hardware coverage is available](https://github.com/Niko1221/Strata/blob/0ad1f3d24c201765f14a0946cff9b4547b2c0daf/AGENTS.md#L146-L148).

If you have one of these GPUs, please compare [v0.2.48](https://github.com/Niko1221/Strata/commit/0ad1f3d24c201765f14a0946cff9b4547b2c0daf) and **one independent head** on the same machine. Use the build commands above with your architecture. Pick a 1214 pack that already runs on your backend. The mixed UD-IQ3_XXS shards are only for the additional rejection test in 12989.

For a short generation check, set `ENGINE` to the executable (`strata-dsv41` or `strata_ds4`), `PACK` to the prepared metadata directory and `GPUS` to `0` or a supported pair such as `0,1`. Start a fresh shell without other DS4 overrides. Run the control on each executable, then repeat on the PR head with the change in its row.

```bash
run_ds4() {
    DS4_PLACE_HASH=1 "$ENGINE" --pack "$PACK" --profile-readonly --gpus "$GPUS" \
        --max-context 4096 --vision off --dspark off --verbose \
        --ids 63356,15,671,17315,30 --temperature 0 --n 16
}
run_ds4
```

| PR and head | Extra check on the PR head |
|---|---|
| [12989](https://github.com/Niko1221/Strata/pull/12989) · [`de7874126`](https://github.com/handmade0octopus/Strata/commit/de7874126d45f0c20f2037f82fff18598cc3f337) | Check normal generation with CPU offload. If you have the mixed pack, point `PACK` at it and repeat. Report where the backend rejects the unsupported combination and the exit code. |
| [12990](https://github.com/Niko1221/Strata/pull/12990) · [`95218fe3d`](https://github.com/handmade0octopus/Strata/commit/95218fe3d76d367be0ad5edf538e6947999fc4e3) | Use `DS4_PACK_WOA=1 run_ds4` with Q8_0 attention slices. Check for normal loading and generation without a `packed wo_a layer` message on these backends. |
| [12991](https://github.com/Niko1221/Strata/pull/12991) · [`88e3e9519`](https://github.com/handmade0octopus/Strata/commit/88e3e9519272194f9ee7b190fa9b93dc18d089e4) | Use `DS4_DECODE_SPLIT=1 run_ds4`. With two supported GPUs, chunking and a YOCO suffix, record the cuts with and without the option. Leave `DS4_SPLIT` unset. A single GPU should still work and cannot test the two-GPU cut. |
| [12992](https://github.com/Niko1221/Strata/pull/12992) · [`bb91c149f`](https://github.com/handmade0octopus/Strata/commit/bb91c149f92607d0ad6c8b0ee20827a5551eb16d) | Use `DS4_WINDOW_STREAMING=1 run_ds4`. Compare the cache and generation logs with the control. The CUDA scheduling option should stay inactive. Report any hang or device error. |
| [12993](https://github.com/Niko1221/Strata/pull/12993) · [`62241992e`](https://github.com/handmade0octopus/Strata/commit/62241992e00994ad1bd3013e0acb84f7f7aa642f) | Check ordinary generation with CPU offload. Try `DS4_EXACT_LANE=1 run_ds4` and `DS4_PLAN_SUM=1 run_ds4` separately. Each should stop at the CUDA-only guard on a valid pack. |

Without weights, device tests can still help isolate kernel failures. HIP: run `ds4_q10_hip_test` (exit 77 is a skip). SYCL: build and run [`ds4_sycl_test`](https://github.com/Niko1221/Strata/blob/0ad1f3d24c201765f14a0946cff9b4547b2c0daf/engine/src/dsv41/sycl/CMakeLists.txt#L259-L268). Apple Silicon: configure the [separate Metal test project](https://github.com/Niko1221/Strata/blob/0ad1f3d24c201765f14a0946cff9b4547b2c0daf/engine/src/dsv41/metal/CMakeLists.txt#L79-L86) with Xcode's Metal toolchain, then build and run `ds4_metal_test`. These checks alone do not exercise the shared model loader.

Please reply on the relevant PR with the two commit IDs, GPU and memory, OS, driver, compiler, pack name, exact commands, exit codes and sanitized output. Flag any skipped test, CPU fallback or token difference. This short check is for correctness. For speed claims, include repeated A/B/B/A measurements of both prefill and decode with the same workload.

## Release reruns

The following selectors all failed or errored in the combined run. The status column shows the **unmodified release** in a clean checkout for each group. From `terminal` run `python -m pytest -q -p no:cacheprovider -o junit_family=xunit2 --tb=no -- SELECTOR` with the listed test IDs. For `py-tools`, insert `--rootdir=..` before `--`. The first two server shards were rerun together. Outside this table, `serve/test_vision_workdir.py::RunningReader::test_a_picture_is_read_after_the_folder_of_a_running_reader_returns` timed out on both builds. Use `-o faulthandler_timeout=10` and an external time limit to capture the waiting stack.

<details><summary>69 failing test IDs and their results on the release</summary>

| Step | On stock | Test ID relative to terminal |
|---|---|---|
| py-tests | failure | `tests/terminal/test_bench_no_server_address.py::NoServer::test_the_command_passes_the_profile` |
| py-tests | failure | `tests/terminal/test_custom_tui_0223.py::CustomRowsTests::test_a_custom_build_is_listed_beside_the_official_one_with_its_name_and_size` |
| py-tests | failure | `tests/terminal/test_custom_tui_0223.py::CustomRowsTests::test_the_fit_follows_the_size_of_the_files` |
| py-tests | failure | `tests/terminal/test_custom_tui_0223.py::CustomModelScreenTests::test_the_model_screen_lists_a_custom_build_with_its_name_and_a_custom_marker_beside_the_official_one` |
| py-tests | failure | `tests/terminal/test_drafting_hardware.py::TheTerminalStep::test_only_flash_next_on_a_cuda_or_hip_engine_gets_the_step` |
| py-tests | failure | `tests/terminal/test_drafting_mixed_vendor.py::OtherCallers::test_runner_auto_signals_and_drafting_inputs` |
| py-tests | failure | `tests/terminal/test_drafting_slot_default.py::TheStart::test_the_ways_back` |
| py-tests | failure | `tests/terminal/test_engine_package_follows_the_chosen_card.py::InstallStep::test_no_gpu_choice_leaves_the_whole_pc_to_decide` |
| py-tests | passed | `tests/terminal/test_hip_start_follows_config_card.py::StartFollowsTheConfigCard::test_only_one_build_installed_is_unchanged` |
| py-tests | failure | `tests/terminal/test_hy4_gguf.py::Catalog::test_a_pc_with_64_gb_ram_recommends_iq2_ch_and_warns_on_q4_k_m` |
| py-tests | failure | `tests/terminal/test_hy4_gguf.py::Catalog::test_all_four_gpu_vendors_get_all_eleven_hy41_builds` |
| py-tests | failure | `tests/terminal/test_hy4_gguf.py::Catalog::test_no_gpu_gets_no_gguf_build_unless_installed` |
| py-tests | failure | `tests/terminal/test_hy4_gguf.py::Plan::test_choices_reach_setup` |
| py-tests | failure | `tests/terminal/test_hy4_gguf.py::Plan::test_gsq_rco_install_plan_aliases_and_expected_files` |
| py-tests | failure | `tests/terminal/test_hy4_gguf.py::Plan::test_no_context_asked_leaves_the_engines_own_fit_and_images_are_on` |
| py-tests | failure | `tests/terminal/test_hy4_tui_ux.py::Hy4TuiWalkTests::test_keystroke_walk_hy4_builds_at_110x40_and_80x24` |
| py-tests | failure | `tests/terminal/test_hy4_tui_ux.py::Hy4TuiWalkTests::test_simulated_intel_arc_and_macos_without_strata_vision_keep_hy4_pictures_on` |
| py-tests | failure | `tests/terminal/test_inkling_lineup.py::Credits::test_the_docs_list_the_five_builds_and_the_gsq_credit` |
| py-tests | failure | `tests/terminal/test_intel_download.py::CanDownload::test_the_families_and_packs_that_download` |
| py-tests | failure | `tests/terminal/test_launch_install.py::Feed::test_make_local_feed_and_a_real_install` |
| py-tests | failure | `tests/terminal/test_launch_install.py::Feed::test_the_release_path_writes_install_manifest_and_the_unchanged_install_sh_installs_from_it` |
| py-tests | failure | `tests/terminal/test_ling32_gui.py::OnAMac::test_the_mac_paths_of_setup_go_to_the_ling_installer` |
| py-tests | failure | `tests/terminal/test_load_context_reader.py::Readers::test_the_table_of_flags` |
| py-tests | failure | `tests/terminal/test_mixed_vendors.py::LaunchMix::test_the_computer_counts_only_the_cards_the_engine_drives` |
| py-tests | failure | `tests/terminal/test_pictures.py::FetchInOwnFolder::test_the_path_the_run_config_names_is_kept_when_its_folder_is_there` |
| py-tests | failure | `tests/terminal/test_pictures.py::FetchInOwnFolder::test_the_section_is_the_one_setup_writes_for_this_card` |
| py-tests | failure | `tests/terminal/test_pictures.py::ReaderRule::test_amd_gets_the_gpu_reader_with_the_cpu_one_behind_it_from_24_gb` |
| py-tests | failure | `tests/terminal/test_prepared_source_stamp.py::Stamp::test_setup_uses_it` |
| py-tests | failure | `tests/terminal/test_shape_prune_pin.py::PruneKeepsThePin::test_a_pin_naming_another_folder_changes_nothing` |
| py-tests | failure | `tests/terminal/test_shape_prune_pin.py::PruneKeepsThePin::test_the_pinned_package_stays` |
| py-tests | failure | `tests/terminal/test_shape_prune_pin.py::PruneKeepsThePin::test_the_previous_package_stays` |
| py-tests | failure | `tests/terminal/test_shape_prune_pin.py::PruneKeepsThePin::test_without_a_pin_the_oldest_goes` |
| py-tests | failure | `tests/terminal/test_tui2_023_versions.py::VersionBump::test_every_place_the_app_version_lives_says_0_2_3` |
| py-tests | failure | `tests/terminal/test_tui2_023_versions.py::VersionBump::test_the_documents_that_state_the_current_version_agree` |
| py-tests | failure | `tests/terminal/test_tui2_023_versions.py::VersionBump::test_the_terminal_is_0_2_4_2_and_control_is_0_1_49_2_while_the_app_stays_0_2_3` |
| py-tests | failure | `tests/terminal/test_tui2_023_versions.py::VersionBump::test_version_prints_the_product_and_the_build` |
| py-tests | failure | `tests/terminal/test_unsloth_gpu_fit_0213.py::TheTerminalMenu::test_the_v100_screenshot` |
| py-tests | failure | `tests/terminal/test_v0245_1_h4_hotfixes.py::TestCrashClassificationAndGpuProbe::test_crash_signal_words_recognises_posix_and_windows_crashes` |
| py-tests | failure | `tests/terminal/test_v0245_r3_lane1_all.py::TestHy41AndKvResidentLauncher::test_kv_resident_and_kv_grow_mistral_and_hy41` |
| py-serve | failure | `serve/test_vision_elastic_http.py::EncoderFailureHTTP::test_real_encoder_failure_retries_and_reaps_each_child` |
| py-serve | failure | `serve/test_web_ime.py::TheFieldsAskTheGuardFirst::test_no_text_field_acts_on_enter_without_the_guard` |
| py-serve | failure | `serve/test_queue_keepalive.py::QueueKeepAlive::test_a_request_cancelled_while_queued_never_takes_the_turn` |
| py-serve | failure | `serve/test_track5a_serve_fixes.py::ExitCodeAndCrashReasonTests::test_exit_code_waits_briefly_when_poll_is_none_on_pipe_close` |
| py-serve | failure | `serve/test_caller.py::CallerIdentificationTests::test_proc_cache_never_stores_cmdline_or_cwd_when_detail_off_and_evicts_expired` |
| py-serve | passed | `serve/test_monitor.py::Monitor::test_queue_wait_and_loading_are_attributed_separately` |
| py-tools | failure | `tools/test_download_source.py::Fetch::test_a_crawl_switches_to_the_faster_other_source_and_says_so` |
| py-tools | failure | `tools/test_download_source.py::Fetch::test_an_error_falls_back_to_the_other_source` |
| py-tools | failure | `tools/test_download_source.py::Fetch::test_both_failing_is_the_error_it_always_was` |
| py-tools | failure | `tools/test_download_source.py::Fetch::test_hugging_face_by_choice_never_touches_modelscope_and_says_so` |
| py-tools | failure | `tools/test_download_source.py::Fetch::test_modelscope_first_with_the_pin_and_both_addresses` |
| py-tools | failure | `tools/test_download_source.py::Fetch::test_shard1_never_switches_host_midway` |
| py-tools | failure | `tools/test_no_memory_plan_text.py::SetupSaysNone::test_the_mac_install_says_none` |
| py-tools | failure | `tools/test_qwen4_intake.py::TablesMatchTheSources::test_projector_types_come_from_the_control` |
| py-tools | failure | `tools/test_qwen4_intel_auto.py::KvResidentUnlockedOnIntel::test_the_function` |
| py-tools | failure | `tools/test_qwen4_intel_auto.py::KvResidentUnlockedOnIntel::test_the_run_config_arguments` |
| py-tools | failure | `tools/test_qwen4_off_stale.py::LaunchOff::test_drafting_off_is_mtp_off_for_qwen4_the_docker_variable` |
| py-tools | failure | `tools/test_qwen4_off_stale.py::PresetKeepsTheOff::test_the_restart_reads_what_was_kept` |
| py-tools | failure | `tools/test_setup_feed_models.py::TerminalAndApp::test_without_a_list_and_with_ling_unreleased_the_table_is_without_it` |
| py-tools | failure | `tools/test_setup_feed_models.py::TerminalAndApp::test_without_a_list_the_table_is_the_same` |
| py-tools | failure | `tools/test_setup_gbk_adapters.py::GbkOutput::test_adapter_list_never_gets_none` |
| py-tools | failure | `tools/test_setup_hy4.py::Offered::test_strata_mcp_install_plan_omits_qwen_drafter_flags_for_hy4` |
| py-tools | failure | `tools/test_setup_mac.py::ControlMode::test_a_big_mac_keeps_the_pack_in_memory_and_adds_the_draft_layer` |
| py-tools | error | `tools/test_setup_modelscope.py::Download::test_the_pin_decides_over_what_modelscope_publishes` |
| py-tools | failure | `tools/test_setup_qwen4.py::GgufBuild::test_each_quant_installs_with_the_same_flow_and_its_own_files` |
| py-tools | failure | `tools/test_setup_qwen4_mac.py::Serve::test_the_draft_layer_is_added_without_touching_the_spec_depth` |
| py-tools | failure | `tools/test_setup_sycl.py::SyclBackend::test_setup_intel_replacements_take_every_argument_of_the_function_they_replace` |
| py-tools | failure | `tools/test_setup_sycl.py::ToSycl::test_pictures_follow_the_one_reader_rule_and_the_vision_section_survives` |
| py-tools | failure | `tools/test_windows_intel_arch_0178.py::DeviceIds::test_the_adapters_of_a_pc` |
| snapshot | failure | `tests/snapshot/test_config_snapshot.py::ConfigSnapshot::test_nv_12gb_streaming__iq3_s` |

</details>
