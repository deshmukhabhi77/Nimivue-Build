# Nimivue-Build

Public build-only repository for Nimivue by Dhiyugata Systems (under Swaraj Enterprises).

This repository reconstructs the application from the [already public 1.0.7 corresponding-source archive](https://github.com/deshmukhabhi77/Nimivue/releases/tag/nimivue-beta-2008), pinned by SHA-256, and a reviewed installer-security, Lunar Wolf branding and adaptive performance overlay to build 1.0.10 (2011). It contains neither private development history nor signing credentials.

## Build and validation

- Run the **Nimivue 1.0.10 unsigned builds** workflow on main using a standard GitHub-hosted Linux runner.
- Verify the source archive and pre/post SHA-256 of every changed file; run four installer-security checks, three branding checks, Spotless, release unit tests, and the optimized preview build.
- Preserve and validate the 46 native library entries from the checksum-pinned, previously published 1.0.6 release; strip APK signatures and align to 16 KiB. Upload only unsigned ARM64 and x86-64 candidates plus validation evidence, retained for three days.
- These are **not installable OTA packages**, and a passing workflow is not physical-device or Play Protect approval. Do not distribute as a release. The official signing, device acceptance, and OTA publication remain separate.

No private-repository token, keystore, passwords, existing private artifacts, user app data, or production release permissions are needed or permitted here. Private signing must occur in a separately controlled environment only after checking build provenance and corresponding source; this workflow can never publish or sign a production OTA.

## Source and licensing

The application-source baseline and corresponding native/dependency sources and notices are available in the public 1.0.7 source archive linked above. The patch and hash manifest describe the application changes; scripts describe the reproduction and postprocessing steps. Existing component licenses and attribution remain in effect. The combined GPL-covered distribution is under GPL-3.0, with original component licenses retained. This repository does not claim ownership of third-party code or certify release readiness.

The previous 1.0.7 OTA was withdrawn; this build does not modify official releases.

## Nimi Engine 2.0

Settings includes Eco, Balanced and Turbo for anime and manga global searches and cover loading. Search limits take effect with a new query. Restart the app for cache, fetch, decode and transition changes. Battery Saver and low-memory limits override the selected mode when evaluated. No database, extension installer, native dependency, reader or player changes in this update.
