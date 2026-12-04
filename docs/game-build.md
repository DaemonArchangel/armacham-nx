# Building and profiling the game on main

The game CI runs on the current repository's main branch, public or private.
There is no second repository requirement. The workflow does not commit the
original executable into Git. Supply the supported `default.xex` as a release
asset, only if you have permission to redistribute it. Assets and generated
game artifacts on a public repository are publicly accessible.

1. Publish a release tagged `game-input` containing the supported `default.xex`
   in this repository. Publishing automatically starts the trace build against
   the current main commit.
2. CI selects a successful unexpired main NVK SDK artifact automatically.
   If none exists, run Armacham NVK driver build first. A manually selected
   successful run ID is also supported. Driver artifacts expire after 14 days.
3. For another configuration, manually dispatch Armacham game build on main.
   Relevant main pushes automatically build trace once the input is present;
   without it, they run the code-generator check and skip the game job.
4. Download the resulting artifact. Keep the matching unstripped ELF and
   build-info.txt for symbolization. Install the NRO/config with your own game
   data, following installation.md.

Modes:
- release: no added trace or SDK sampler, no PGO (comparison baseline).
- trace: frame/renderer/GPU CSV enabled, SDK sampler disabled.
- stack: CSV plus SDK profiler and IPC wrappers. Create an empty
  `sdmc:/switch/fear-nx/logs/rex/perfil_pilas.flag` before launch to enable
  active 1 ms stack sampling. The SDK produces `rex_perfil.log` in that
  directory. Sampling pauses threads and perturbs frame timing; use trace mode
  for quantitative FPS comparisons. Remove the flag after a capture.

The CLI archive is pinned by its upstream SHA-256 and checked for v0.10.0.
The workflow uses the existing game's manifest, direct-call audit, and
ARM64/NRO checks. It uploads no raw XEX or C++ translation. Its NRO/ELF contain
the game translation; artifacts in a public repository are public. The workflow has not yet run
with game inputs. PGO is deliberately off in all three modes for comparison;
do not infer that this baseline equals the upstream PGO release.

## Analyzing captures

Run the frame analyzer on the saved CSV:

```sh
python tools/profiling/analyze-frame-trace.py armacham-frame.csv --hitch-ms 50 --worst 20
```

The report contrasts slow intervals with normal intervals for each available
numeric workload counter, and preserves the worst individual rows.
Asynchronous completion metrics are not proof of a hitch's cause.

For stack captures, keep the exact unstripped ELF from the same build.
The SDK logs addresses relative to its runtime `_start`; the symbolizer adds
the ELF's `_start` address, then resolves sized text symbols. It annotates
translated sub_/__imp__sub_ names with the original PPC function entry
address, not an exact PPC instruction address. It leaves out-of-range
addresses unresolved and does not infer or validate build identity from a log.

```sh
python tools/profiling/symbolize-stack-log.py rex_perfil.log fear_nx.elf --nm aarch64-none-elf-nm > annotated.log
```
Use the devkitA64 nm binary (full path if necessary). Do not use an ELF from
a different configuration or commit.

## Matched performance comparisons

Copy tools/profiling/comparison-example.json alongside your traces and replace
every placeholder with actual run metadata. Capture at least three independent
baseline/candidate pairs with the same title, checkpoint and route, console,
handheld/docked mode, actual clocks, settings, cache state, trace mode, PGO and
driver. Alternate baseline and candidate runs to reduce order effects. Do not
compare a cold cache with a warm cache or stack sampling against trace-only.
The comparison window is relative to the first recorded swap; ensure the same
gameplay segment is represented and capture long enough for the entire window.

```sh
python tools/profiling/compare-traces.py comparison.json > comparison-report.json
```

The tool rejects mismatched recorded conditions, reused traces, different
schemas, incomplete windows and fewer than three pairs. It reports the median
paired change, range of changes, improved pair count, and per-run metrics
including p50/p95/p99/max frame intervals and hitch rates. It does not pool
frames across unequal runs, assert statistical significance, or verify the
accuracy of manually recorded conditions. Use the same driver/settings for
code comparisons; separate experimental changes need an explicit new protocol.

## First verified game input

The supplied original F.E.A.R. executable was inspected outside GitHub:
19,251,200 bytes, SHA-256
e7fccdf6dd57bb58d10efbdd0b2ca567b8cece5b6a3fc696c7fca879aaea2792.
It matches the CMake and workflow revision guards. It has not been
committed or uploaded by the assistant. The owner must supply the
same-repository release asset. The game workflow also compares the downloaded
driver artifact's recorded Mesa base and eight patch hashes with the current
source before linking.

## Alternative input without a release

If the release interface is unavailable, the same main workflow also accepts
`ci-input/default.xex` uploaded as a regular repository file. Open the
ci-input directory, use Add file / Upload files, and commit to main. The
workflow checks file metadata before starting and the exact SHA-256 before
codegen. This option is only for an executable you have permission to
redistribute: it becomes public and remains in Git history. Release assets
are still supported, and no new private repository is required.
