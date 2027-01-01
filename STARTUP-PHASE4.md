# Phase 4 — Startup speed and battery efficiency (review only)

Based on passing Phase 3 commit f99e2b84cb7bcced515ba954dbc26aca19c8912d, workflow run 53121033399, artifact 18394044807 (SHA-256 b344b0c08f6d280e759c4408b047bc0d277dd0b5aca3f6b15e034e026deeebc6). All 97 JVM tests passed. The CI formatting patch was empty, so exact Phase 3 source hashes are valid without further formatting.

## Changes

- Remove the artificial 500 ms minimum splash hold when initialization has completed; keep the readiness guard, intent/Incognito ordering, database migration barrier, and existing 5-second splash timeout. This removes a fixed delay, not a measured 500 ms device speedup.
- Keep legacy OTA cleanup before verified updater scheduling, with the existing OTA work IDs, channels, checks, and schedule. Perform the WorkManager calls and legacy cache file removal on the IO dispatcher rather than the UI thread, serialized across activity recreation.
- Automatic extension checks wait until the main activity has been resumed for two seconds and are dispatched to IO. Foreground lifecycle cancellation stops cooperative queued checks; the old extension loader has blocking sections and cannot be assumed to stop synchronously.
- A process-wide coroutine mutex prevents duplicate concurrent launch checks. Independent persisted anime/manga timestamps rate-limit a normally completed check to 12 hours and a failed/interrupted attempt to 30 minutes. Offline/unvalidated connectivity consumes no attempt. Future timestamps after a clock correction do not indefinitely suppress checks. An API that catches individual repository failures can still return normally; a completed timestamp denotes a finished attempt, not proof that every repository succeeded.
- Manual extension browsing/refresh, actual extension classes/installer/trust, notification policy, player/decoder, Nimi Engine, package, permissions, signing, and the live app update remain unchanged. Automatic extension checks may be delayed compared with checking every launch; users on unvalidated networks can use existing manual refresh.

## Validation

Exact six-path overlay, compile and run all expected 105 JVM tests including eight new gate tests and six existing/updated splash tests, plus prior engine/OTA/player/security regressions. No APK assembly, signing or publishing.

Proposed intervals and foreground delay are engineering defaults, not measured battery improvement. Benchmark cold/warm startup (including deep links, upgrades and configuration recreation), monitor battery/network traffic across repeated launches, test offline/reconnect, and exercise external player/PiP and full-screen/lock behavior on a physical phone before release. Regenerate and compare baseline profiles when preparing a release build; no benchmark was fabricated by this review.
