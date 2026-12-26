# Nimivue-Build

Public build-only repository for Nimivue by Dhiyugata Systems (under Swaraj Enterprises).

The 1.0.17 (2018) unsigned candidate reconstructs the application from the [already public 1.0.11 corresponding-source archive](https://github.com/deshmukhabhi77/Nimivue/releases/tag/nimivue-beta-2012), pinned by SHA-256, and reviewed 2013 and 2014 source-only installer-security overlays plus the 2015 Nimi Engine and player-lock stability overlay and the 35-file Phase 2 extension artifact and repository trust overlay, the exact reviewed 2016 formatting patch, and six source changes binding manga extension installs to the selected publisher fingerprint, and four player lifecycle source changes to serialize native access and cancel stale callbacks during screen lock. The preceding build 2012 OTA remains withdrawn. This repository contains no private development history or signing credentials.

## Build and validation

- Verify the source archive, application tarball, and pre/post SHA-256 of all 24 files in the 2013 overlay and six files in the 2014 installer-integrity overlay, 12 files in the 2015 stability overlay and 35 files in the 2016 extension trust overlay, 10 recorded formatter changes, and six files in the 2017 publisher snapshot overlay, and four files in the 2018 player lifecycle overlay.
- Run the installer-security, extension-trust and branding checks, Spotless, release unit tests (player, Nimi Engine, installer and artifact trust policies), then optimized preview compilation.
- Reuse and validate the 46 native entries from the checksum-pinned previously published 1.0.6 release; strip signatures and align to 16 KiB.
- Verify actual merged manifests for both ABI variants, including permitted permissions and non-exported installer components.
- Upload only unsigned ARM64 and x86_64 APKs and validation evidence. These are not installable OTA packages. Official signing and physical-device and Play Protect acceptance remain separate. The 2013 device test was blocked; this build corrects specific signer/version and repository-trust gaps but does not establish Google approval. Do not publish an OTA until security review and device validation pass.

No private-repository token, keystore, passwords, existing private artifacts, app data, or production release permissions are required or permitted. This workflow cannot sign or publish a production OTA. It restores Nimi Engine as a bounded cover/search engine with Eco, Balanced and Turbo; preserves installer security, software-decoder default and rewind cache limits; and closes the player on screen lock after saving progress. Reopen the episode after unlocking. Phase 2 requires explicit approval of the exact installed extension artifact, independently reviewed publisher fingerprints for repo enrollment/re-enrollment, and verifies catalog SHA-256 when available. Legacy private files are retained but not executed. Physical-device reboot testing, APK upgrade/data continuity and Play Protect review remain pending; this is not an OTA release.

## Source and licensing

The application baseline, corresponding native/dependency sources and notices are provided in the published 1.0.11 source archive. The source-only patch and hash manifest describe reproducible modifications. Existing component licenses and attribution remain in effect; the combined GPL-covered distribution is under GPL-3.0 with original component licenses retained. This repository does not certify release readiness or claim ownership of third-party code.
