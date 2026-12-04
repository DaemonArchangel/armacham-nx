# Asset-free GPU smoke test

This is not F.E.A.R. It exercises the shared runtime's graphics factory and
headless Vulkan provider, GPU buffer fill, fence synchronization, memory
readback and optional timestamp queries. No game files are needed.

Use the successful NVK workflow artifact from the commit introducing this
test or later. The earlier 7535eb6 NRO is only a link/factory probe.

1. Extract armacham_link_probe.nro to sdmc:/switch/.
2. Launch hbmenu using title takeover (hold R while launching an installed
   title). Do not use Album/applet mode.
3. Leave clocks unchanged and launch the probe.
4. Expect graphics factory OK, GPU identification, successful Vulkan stages,
   and verification of all 16,384 words. Timestamp queries may be skipped if
   unavailable. If a query pool is created, its result must be readable.
5. Record RESULT and the separate timestamp status, then press + to exit.
6. Copy sdmc:/switch/armacham-probe.log and any crash logs. Record whether exit
   was clean, handheld/docked mode, and actual clocks if available.

The log is overwritten on launch and flushed after each stage. If a driver
call wedges, the last logged stage can help identify the failure. A fence
wait has a five-second timeout, but cleanup may still block in device-idle.
This test does not exercise presentation, shader translation, guest execution,
or game frame rates. A zero timestamp span is not a calibrated timing result.

## Physical results and orderly exit

The first physical test (157ff71 build, Switch OLED) passed the graphics
factory, NVK device creation, fence, memory readback (16,384/16,384 words)
and timestamp query (64 valid bits, nominal 8,928 ns). The user reported a
crash upon exiting. The test previously returned from main rather than using
the pinned SDK's orderly application-exit path. The SDK documents that
returning to hbloader can leave its global runtime threads alive; its crash
hook also treats libc exit() as abnormal. The revised probe uses the same
__nx_applet_exit_mode=1 / __libnx_exit sequence as the SDK game entry point,
after GPU resources and console teardown. It records exit breadcrumbs.
This is a probable cause, not a confirmed crash diagnosis.

Retest the updated NRO after its workflow passes. The expected final log
line is "EXIT: console closed; requesting Horizon process exit". It must
return cleanly to HOME; the orderly application exit need not return to
hbmenu. If it crashes, provide the new probe log and any
sdmc:/switch/logs/rex/rex_crash.log or Atmosphere crash report.
