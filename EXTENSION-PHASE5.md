# Phase 5 — Extension installer and management reliability (review only)

Based on passing Phase 4 commit b9a209734b93721bf57d7f22625bcbba063879e2, workflow run 53122620968 and artifact 18395430967 (SHA-256 1a0623174043948d30297489f6b7ccdab30459584821c2aff4d99cd7f42be13e). All 105 JVM tests passed; the CI formatter patch was empty.

## Changes

- Both normal Android system-package-installer paths copy the already validated, read-only staged APK in a coroutine on IO, with a bounded 64 KiB buffer, exact-size validation and cancellation checks. Session creation/commit and callback routing remain serialized on the service thread. Before committing or opening the user confirmation, require the same active request. Closing the preparation scope abandons the active session and reports failure for active and queued requests.
- Shared FIFO rejects duplicate download IDs and never stops the foreground service merely because the pending list is empty while an install is active.
- Download flows are cold and claim package ownership on Main, refuse duplicate active requests rather than replacing them, poll DownloadManager on IO, and cancel/clean up their own download/session when collection ends, including a cancelled or failed request. A cancelled flow cannot cancel a newer request for the same package; cancelled staging checks its coroutine between buffer reads. These changes preserve the existing verified staged-file handoff and digest, publisher, version, extension feature and signer checks.
- Anime and manga extension list screen models coalesce source rows for the same package, claim one active operation per package, cancel the owning coroutine even before DownloadManager registration, and keep errors visible via the existing Retry action until a user retries. Error state is screen-local and not a persistent log. A stale catalog selection returning no data is shown as a failure, not a successful install.
- No changes to repository trust, signer lineage, approval identity, extension loading, Android permissions, legacy interactive install activity, app package, playback, Phase 4 startup policies, signing or OTA. No new catalogs or automatic extension installs.

## Validation and limits

Verify exact sixteen-path source overlay; run earlier security and integration checks, plus 12 new JVM tests for queue lifecycle, duplicate detection, cancellation, retry UI state and bounded session copy. CI expects 117 tests in total. No APK assembly, signing or publishing.

Physical Android device testing is still needed for user cancellation during download/copy, installation prompt rejection, permission/Play Protect prompts, same-package retries, low storage, bulk updates, both extension types and legacy installer behavior. Cancellation of a blocking read or a session already committed to Android is best-effort; the platform may finish an already approved installation. Moving APK copy off Main is a code-level improvement, not a measured ANR/battery or installation-speed result. The existing live build 2021 remains unchanged.
