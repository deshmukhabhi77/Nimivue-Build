# Phase 3 — Nimi Engine memory and search efficiency (review only)

This branch starts at the passing Phase 2 review commit a469c8db3582388fa1452dd70c0ff85208ec9c28 (run 53119028555). The exact formatter patch from its validated artifact is replayed before the new nine-file overlay.

## Changes

- Eco: up to 2 parallel sources, 16 MiB maximum strong-reference image-cache budget.
- Balanced: up to 3 parallel sources, 32 MiB maximum image-cache budget.
- Turbo: up to 4 parallel sources, 48 MiB maximum image-cache budget.
- Low-RAM devices: 1 source, 12 MiB maximum image-cache budget; Battery Saver keeps Eco behavior unless the low-RAM override wins.
- Cache budget is the smaller of the old percentage of the app's configured/runtime heap and the new mode ceiling. Settings show the effective budget in whole MiB. These are proposed engineering limits, not measured device RAM savings; disk cache, live images, native allocations and decoder buffers are outside this budget.
- Anime and manga source search now start a fixed number of coroutine workers per search rather than one waiting coroutine per source. Each worker owns the complete network, local conversion and result publication pipeline. The original source-level error behavior remains; actual query cancellation stops queued work, including during result conversion. Limits are per search, not a global cap across screens. The existing sorting, filtering and result-reuse behavior remains.
- Image fetch/decode dispatcher limits, quality, animation, native player and player cover-cache release path remain unchanged. No new trim callbacks, background polling, permissions, package/signing or OTA changes.

## Validation

Run installer/security/branding/OTA static checks, scoped engine integration checks, Spotless and the Android JVM unit test suite (including 6 new test cases). Check cancellation, full-pipeline concurrency, exact-once source processing, empty/single-source search, old heap percentage and absolute cache caps, and existing player/OTA regressions. Do not assemble, sign or publish an APK.

Physical Samsung Galaxy A15 5G and other device RAM/latency measurements, low-storage/network cases, playback buffering/ANR verification, and settings restart behavior are separate release gates. Smaller cover caches may increase image cache misses/reloads; holding the slot through conversion may reduce raw throughput on some fast networks. Measure and tune before release. Live beta build 2021 is unchanged.
