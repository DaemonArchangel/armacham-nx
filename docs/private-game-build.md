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
