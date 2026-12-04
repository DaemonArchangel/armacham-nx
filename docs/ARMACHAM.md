# Armacham-NX engineering charter / handoff

## Scope

Two separate NROs, one shared foundation. The original F.E.A.R. remains in
the existing fear-nx package until a deliberate migration. F.E.A.R. Files will
have its own executable, manifest, assets, settings, saves and cache. No
collection launcher is required. The Files target is not yet implemented.

Reference upstream baseline: infriker/fear-nx v0.2.1, commit
e2f52cd8591d69169f678d5d8a54e23e9ee060d1. Target: Horizon/Atmosphere on original Switch hardware,
with stock clocks as the primary performance target.

Reference for Files and higher-level graphics interception:
https://github.com/Juansolo457/fear360-recomp
Files title ID 565507E8, reference XEX SHA-256
a51deed1dc0842af32a3a2b811674552f4ae5b6339ce8b9abe0eabe14ba6c7eb.
Do not reuse original game hook addresses without independent validation.

## Iteration 001: baseline

- Host CI runs standalone renderer/math/trace tests and SDK patch integrity
  checks. The SDK-dependent button binding and resolve-layout tests and ARM64
  build are not yet covered. Green host CI is not proof of Horizon runtime compatibility.
- ARMACHAM_FRAME_TRACE=ON adds a bounded 18,000-swap recorder to the
  native Vulkan command ring. Release builds leave it compiled out.
- Build following building.md, adding -DARMACHAM_FRAME_TRACE=ON to CMake
  configuration. Use a separate output directory from normal and PGO builds.
- Trace records swap entry timestamps (including any pre-present pacing),
  not scanout, GPU completion, or game logic time. No per-frame disk I/O.
  Clean shutdown writes armacham-frame.csv to the configured cache root
  (normally sdmc:/switch/fear-nx/cache/). Copy it after each run; subsequent
  successful runs overwrite it. Forced termination may lose the capture.
  First sample has no interval; the capture stops after 18,000 swaps.
- Analyze using python tools/profiling/analyze-frame-trace.py path/to/armacham-frame.csv.
- Preserve upstream settings, test handheld and docked separately with stock
  clocks. Record actual clock settings, scene, cold/warm shader cache,
  settings and build ID. Repeat matched runs at least three times.
  Use the same save/checkpoint and gameplay path for comparisons.
- Keep proprietary assets and generated game sources outside public CI.
  Full ARM64 compilation requires the validated original XEX, generated
  translation, patched SDK and NVK archives as documented in building.md.

## Next

1. Verify host CI and establish an authorized asset-backed ARM64 build.
2. Measure cold/warm traces in matched quiet and heavy combat scenes.
3. Instrument game thread and native ring work, shader pipeline creation,
   resource uploads, waits, GPU timestamps, memory and I/O.
4. Use evidence to pick native replacements and graphics interception work.
5. Bring up Files as a separate NRO using its own manifest and title-specific
   hooks; share platform code and diagnostics. Test both campaigns.

## Iteration 002: command-ring workload telemetry and SDK preparation

Extended CSV rows include PM4 packet and word counts (including nested
packets), renderer Draw/Resolve invocations (not completed GPU draws),
WAIT_REG_MEM calls, timeouts and CPU microseconds, pacing CPU wall time
(including any flush), and previous renderer Swap call wall time. Counters
describe work between swap entries; discard the first row for interval
statistics. These timings are not GPU timestamps and may include scheduling
or synchronization. The analyzer also accepts iteration 001 CSVs.
All counters are on the ring thread and compiled out of normal builds.

Run python tools/switch/setup-sdk.py from a clean checkout to prepare the
pinned SDK with all three patches and verify the submodule set. The script
refuses to overwrite an existing checkout. --no-submodules verifies patch
application only; CI uses this mode and runs the SDK button mapping test.
The SDK-dependent texture resolve comparison still requires its dependencies.

Full NRO compilation and hardware measurement remain unverified.

## Iteration 003: renderer workload and asynchronous compilation

The extended trace now captures pipeline lookup hits (including cached failed
handles), pending lookups, new requests, build attempts and wall-time; shader
translation requests, attempts and wall-time; explicit draw skip paths;
vertex/index bytes hashed and uploaded; texture uploads, hash bytes, pending
lookups and resolve hits. Worker results are attributed to the interval in
which the ring drains their completion queue, not necessarily the interval
in which compilation started. Worker time can overlap ring and GPU work and
must not be added to frame time. Pipeline map hits exclude the separate
draw-state fast path. Explicit skip counts do not include every early
return. Texture counts use existing ring-owned cache statistics. The
analyzer remains backward compatible with previous trace formats.

Normal builds retain their previous code paths. The host tests exercise
the counter delta and CSV schema; the actual renderer integration still
requires ARM64 compilation and physical Switch validation.

## Iteration 004: GPU submission spans and synchronization

Optional profiling builds allocate two timestamp queries per existing submission
slot, if the graphics queue advertises valid timestamp bits and all entry
points and pools are available. Reset and start are recorded in setup, end
after the main command buffer's render pass and recorder drain. Results are
read only after the existing fence completes, without query WAIT flags.
Timestamp subtraction handles queue-specific wraparound. Pool allocation
failure disables GPU queries without disabling CPU telemetry.

Submission metrics include successful/failed submits, completed query
samples/misses, nominal GPU span nanoseconds, fence wait calls/time/errors,
recorder drain and texture upload wait times, and stream pressure events.
GPU spans are attributed to the interval in which their fence is observed;
they may overlap and are not per-frame GPU busy time or display scanout.
The NVK timestamp period needs device calibration. Zero samples mean no
usable observation, not zero GPU work. Shutdown-only completions can be absent
from the trace. No changes to existing submission error recovery in this pass.
The analyzer accepts earlier CSV schemas and reports mean observed GPU span
only when samples exist. ARM64 and physical device validation are pending.

## Iteration 005: asset-free Switch compile gate

ARMACHAM_NATIVE_PROBE=ON configures a separate object-only project path in
the existing CMake project. It uses the real native renderer source list,
SDK usage requirements, and Horizon toolchain. It compiles both the normal
and trace-enabled versions of native_system, native_renderer,
native_textures and native_geometry_shaders. It does not compile title
hooks, translated gameplay, the complete SDK runtime, link an ELF, or
produce an NRO. It intentionally does not bypass executable checks in the
normal build path. Use a fresh build directory: probe mode sets the SDK
compile-only cache option.

The Switch compile workflow prepares the pinned SDK and submodules, builds
the existing pinned toolchain Dockerfile, builds the eight native objects,
and checks their ELF architecture. Its CI results remain to be verified.
Full asset-backed builds still require a legitimate XEX and NVK archives.

## Iteration 006: driver CI and verified ARM64 renderer

Iteration 005 passed both workflows at c1a7b836b7718d61ea570d61d113a0ed6ff7c4f1.
All eight native objects were compiled as AArch64, in release and trace modes.
This validates the actual renderer integration at compile time, not link or
runtime behavior.

The separate NVK driver workflow builds the documented pinned Mesa revision
and eight patches in Linux Docker, using the existing Switch toolchain base
digest. It stages the merged Vulkan archive with the existing AArch64 object
validator and records the Rust archive member list, archive SHA-256 hashes,
patch checksums and toolchain versions. Only open-source driver build outputs
are uploaded; no game data or translated code. Driver CI runs on changes to
the driver recipe or patches and on manual dispatch, not every renderer edit.

The Rust nightly, pip packages and cargo-installed tools in the upstream
Dockerfile remain floating; the recorded versions are provenance, not a
claim of bit-for-bit reproducibility. The first driver CI run is unverified.
The driver archive still needs a full link and hardware validation.

## Iteration 007: NVK staging fix and shared-runtime link probe

At 8f2470ceb8d66c312be1bbd6bd92ef88f1b3dc69, host and ARM64 workflows passed.
NVK compiled and staged 1,577 validated AArch64 objects; both archive hashes
passed. Artifact upload was skipped because the root-owned output directory
prevented the host runner from writing image-id.txt. The corrected workflow
creates the directory on the host and restores its ownership after staging.

After driver artifact publication a separate native-link job downloads and
checks the archives, prepares the full SDK, and builds a profiling-enabled
asset-free NRO via ARMACHAM_LINK_PROBE. The executable references the real
graphics-system factory and links the existing SDK runtime and driver
through the normal SDK helper. It checks ELF architecture and the NRO magic.
It does not load guest code, initialize the GPU or prove gameplay or Vulkan
correctness. It is distinct from the game NRO, and no game files are needed.
The corrected staging and new link job await CI verification.

## Iteration 008: verified linking and on-device GPU smoke test

All five jobs across the three workflows passed at 7535eb69308e48c4d09f546b541f67c63fe4f4f2.
The NVK SDK and factory-only NRO artifacts were published in run 47376473775.
The new probe now submits a 64 KiB buffer fill, checks 16,384 words after
fence completion, and reads optional timestamp queries. It writes a flushed
SD log and waits for Plus before exiting. See [gpu-probe.md](gpu-probe.md).
The new probe is not yet compiled or physically tested. Game code generation
and full game linking still require the supported original executable.

## Iteration 009: GPU probe build verified; private game CI

All five jobs passed at 157ff71ccd00f0ac27c607a1a19c04e6630455b3.
GPU probe artifact 15866935751 and NVK SDK artifact 15864892629 are available
from run 47380956784. Physical validation is still outstanding.
The new game-build workflow verifies the upstream Linux ReXGlue 0.10.0 CLI
in public CI, and only in a separate private repository may a manual job
retrieve a supported XEX and driver artifact, codegen, link and package the
game. Release, trace and SDK stack-sampling modes use no PGO for matched
comparisons. See [private-game-build.md](private-game-build.md).
No private repository or game input was supplied; full build remains untested.

## Iteration 010: verified host codegen and actionable profiling analysis

All applicable jobs passed at 56b43ec79c55315d713819f094ba91d996bff2a1.
The private-game job skipped as designed on the public fork. The Linux
ReXGlue CLI checksum and version were verified; game codegen is not yet tested.

The trace analyzer now reports configurable hitch thresholds, slow vs normal
workload means and ratios, time share and worst individual interval records.
A separate CPU log symbolizer resolves SDK image-relative addresses against
the matching ELF's _start and sized text symbols, tagging translated PPC
function entries without claiming instruction-level mapping. Synthetic tests
cover comparison, symbol aliases, symbol boundaries and missing _start.
These changes await CI verification. No game input or hardware logs are
available yet; no performance improvement is asserted.

## Iteration 011: matched-run performance comparison

Host validation passed at 89e5ab8d6ec30d7161173364b24492feb4521386.
Added a repeated paired-trace comparator and example manifest. It enforces
matching reported conditions, distinct build IDs, unique traces, identical
CSV schemas and complete time windows, with a minimum of three pairs.
It reports median paired FPS/frame-time/hitch-rate differences, their range,
and how many pairs improve. No statistical significance or physical
performance gain is claimed. Synthetic tests extend the existing analysis
suite; new CI results and actual device captures are outstanding.

## Iteration 012: first physical GPU pass and exit repair

Host tests passed at aa82759d654dd62a48758e8df75eb9f5f4e47bb5.
The user tested the 157ff71 GPU probe on physical Switch OLED: graphics
factory, NVK GM20B, fence, readback of all 16,384 words and timestamp read
all passed. Timestamp valid bits 64, nominal duration 8,928 ns; not calibrated.
The user reported an exit crash. The probe returned from main, unlike the
SDK's normal Switch entry point, which documents a global-thread/hbloader
lifetime problem and exits through __nx_applet_exit_mode=1 / __libnx_exit.
The probe now follows that path with exit breadcrumbs. Root cause and
clean exit still need physical confirmation.

The supplied original XEX matches the required SHA-256 and size 19,251,200.
It remains outside the public repository. Game compilation is pending
transfer to a private build environment; the available GitHub connection
cannot upload a binary release asset or create a repository. Private build
driver provenance now checks the Mesa base and patch hashes. New CI results
are outstanding.

## Iteration 013: game CI on main

The owner requested the existing public main repository for game CI. Removed
the private-only restriction. The preflight finds the game-input release and
a successful unexpired main NVK SDK artifact. Publishing that release or
manually dispatching on main starts the full build; relevant main pushes
also build trace when the input is present. Without the input, push CI
checks the CLI only. Release events resolve main to an exact commit SHA.
The existing XEX checksum and driver provenance gates remain.
Raw XEX and generated source are excluded from output artifacts. Public
NRO/ELF artifacts contain translated game code and are publicly accessible.
The uploaded input is accessible in the conversation, not the GitHub runner;
the GitHub connection cannot upload a binary release asset or dispatch the
workflow. The owner must supply the release asset if authorized to distribute
it. No full game build or release has been created yet.
Host/codegen passed at 7e89510; ARM64 and NVK were running when checked.
See [game-build.md](game-build.md).

## Iteration 014: direct repository input alternative

At 07a702a the host, input discovery and codegen checks passed; the actual
game job skipped because no release asset existed. The owner reported
that the release input method did not work. The workflow now also accepts
ci-input/default.xex at the exact selected main revision, validates the
file size in preflight and the existing SHA-256 before generation. Pushes
to ci-input trigger game CI. Only that exact path is exempted from the
XEX ignore rule. No executable was uploaded by the assistant. The
repository is public; use this option only with redistribution permission.
The new input path awaits CI and an actual uploaded file.

## Iteration 016: full game link succeeds; staging permissions fixed

The owner uploaded ci-input/default.xex at 8261277cda3ef9d549aa58f60dbb50bbe424216c.
Run 47406519118 verified the XEX checksum, downloaded and verified the NVK
SDK (run 47380956784), generated the translation, completed all 902 Ninja
operations including 199 adapted guest units, linked fear_nx and verified
24,222 direct guest-call targets. AArch64 and NRO header checks passed.
The first game artifact was not published: Docker created out/ as root,
so the runner could not create out/game-package despite changing the
ownership of out/game. Fix: create both directories on the host before
Docker, restore ownership of game outputs, and stage/check the package in
a separate step. No renderer, guest compiler flags, or runtime behavior
changed. New build CI is outstanding.

Host validation passed at 8261277. The separate exit-fix probe workflow
47404402453 passed both driver and native-link jobs, and published its NRO.
The probe's orderly shutdown has not yet been retested on the console.
The first full game NRO was built but not retained as a downloadable artifact;
gameplay and performance remain unverified.

## Iteration 017: first downloadable gameplay profiling build

Both workflows and all five jobs passed at d5faa4d73816ba1a5e8e7fe0d62f3e32f8b37e38.
Run 47413880529 published trace artifact 15884827758 (76,110,678 compressed
bytes). The staging fix is verified. Hardware gameplay is not yet tested.

Main game CI now builds trace and stack as independent matrix jobs, retaining
manual single-mode dispatch. Both use one source SHA and driver selection;
a failure in one does not cancel the other. Each artifact includes a
matching sized nm symbol table and driver archive checksums, and package
checksums cover the new metadata. The symbolizer accepts the exported
table without a local devkitA64 installation. The SDK APM path is a no-op
with the supplied gpu_mhz=0 setting. The stack sampler perturbs timing,
so trace builds remain the FPS comparison baseline. See game-build.md for
the first physical gameplay capture procedure. New CI and hardware tests
remain outstanding; no game logic or renderer behavior changed.
