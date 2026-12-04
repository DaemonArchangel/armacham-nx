# Building and profiling the game using private CI

The public fork builds and tests the open-source native runtime only. The game
build workflow has a hard private-repository guard and checks visibility again
before fetching assets. Do not upload your executable or generated translation
to the public fork. Use a separate private repository containing the same source
(with permission to use your own game dump); no private repository is created
by this workflow.

1. In the private repository, upload the supported original `default.xex` as
   a release asset. Record the release tag. It must match the manifest's
   SHA-256, not merely the filename. Do not publish this asset publicly.
2. Run Armacham NVK driver build in that private repository and record its
   successful run ID. Driver artifacts expire after 14 days.
3. Dispatch Armacham game build, specifying the private release tag, driver
   run ID, and build mode. The public fork skips the private-game job.
4. Download the private artifact. Keep its matching unstripped ELF and
   build-info.txt for symbolization. Do not distribute the private package.
   Install only the NRO/config into the existing game package with your own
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
the game translation and are therefore private. The workflow has not yet run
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
It matches the CMake and private workflow revision guards. It was not
committed or uploaded to the public fork. Transfer it only to the private
release asset described above. The game workflow also compares the downloaded
driver artifact's recorded Mesa base and eight patch hashes with the current
source before linking.
