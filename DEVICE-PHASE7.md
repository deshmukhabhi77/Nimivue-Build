# Nimivue Phase 7 — integrated physical-device candidate

Base: Phase 6 reviewed commit 77e660c1da34e8d74720241c6d514b85abf74fdf (124/124 JVM tests and no formatting changes).

- Candidate: Nimivue Test, 1.0.21-phase7, test build 2022.
- Package: com.dhiyugata.nimivue.phase7 (distinct from public com.dhiyugata.nimivue.beta).
- ARM64 only, non-debuggable optimized preview; public build 2021 and its OTA files are unchanged.
- Defaults to app-specific storage (private internal fallback). Do not select the production storage folder, import production backups, or update/remove extensions used by production during initial tests.
- Public OTA checks/install cannot run from this test package; its update screen explicitly identifies the test build.
- The final APK uses the exact verified 23 native libraries from public build 2021, preserving its native compatibility policy. Manifest permissions and exported components are checked against that APK.
- The APK is signed using a disposable test-only certificate; it cannot upgrade the production app. A replacement test build signed with a new key requires uninstalling this test app, which removes its private test data. No permanent signing keys are used.
- CI reruns all 124 JVM tests and verifies package, label, signature, 16 KiB native alignment, payload and checksums.
- No release or public OTA is published. The APK is an explicitly approved public GitHub Actions test artifact only.

## Device checklist (Samsung Galaxy A15 5G)
1. Keep build 2021 installed; back up its data independently. Install the new *Nimivue Test* app.
2. Make sure the production app is closed before the test. Use test-only storage and trusted test sources; do not uninstall production extensions.
3. Select Balanced Nimi Engine; open several authorized or locally provided videos and verify UI remains responsive during buffering.
4. During buffering, try Back, scrub, play/pause, rotate, and lock/unlock. Repeat with normal and slow connections. Note any ANR or device restart.
5. Confirm navigation badges, library selection, search cards, extension failure/retry labels, settings layout, and dark/light themes. Try font size 130–150%.
6. Check that the update screen reports OTA disabled; verify the production app remains installed and retains its settings and library.
7. If Android Play Protect displays a warning, allow scanning; do not disable Play Protect or bypass a security block. Report the warning, device logs, and reproduction steps.
8. Do not treat this candidate as a public update until authorized real-device testing passes.
