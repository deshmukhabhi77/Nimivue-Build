# Nimivue-Build

Public build-only repository for Nimivue by Dhiyugata Systems (under Swaraj Enterprises).

The current 1.0.12 (2013) unsigned candidate reconstructs the application from the [already public 1.0.11 corresponding-source archive](https://github.com/deshmukhabhi77/Nimivue/releases/tag/nimivue-beta-2012), pinned by SHA-256, and a reviewed source-only installer-security overlay. The preceding build 2012 OTA remains withdrawn. This repository contains no private development history or signing credentials.

## Build and validation

- Verify the source archive, application tarball, and pre/post SHA-256 of all 24 changed app files.
- Run the installer-security and branding checks, Spotless, release unit tests (player and installer policy), then optimized preview compilation.
- Reuse and validate the 46 native entries from the checksum-pinned previously published 1.0.6 release; strip signatures and align to 16 KiB.
- Verify actual merged manifests for both ABI variants, including permitted permissions and non-exported installer components.
- Upload only unsigned ARM64 and x86_64 APKs and validation evidence. These are not installable OTA packages. Official signing and physical device and Play Protect acceptance remain separate.

No private-repository token, keystore, passwords, existing private artifacts, app data, or production release permissions are required or permitted. This workflow cannot sign or publish a production OTA. It preserves the Nimi Engine rollback and player stability changes.

## Source and licensing

The application baseline, corresponding native/dependency sources and notices are provided in the published 1.0.11 source archive. The source-only patch and hash manifest describe reproducible modifications. Existing component licenses and attribution remain in effect; the combined GPL-covered distribution is under GPL-3.0 with original component licenses retained. This repository does not certify release readiness or claim ownership of third-party code.
