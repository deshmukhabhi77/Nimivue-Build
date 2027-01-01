# Nimivue Phase 8 — production-compatible beta candidate

Version 1.0.21, build 2022, package com.dhiyugata.nimivue.beta (the package of the existing public build 2021).
Base: exact passing Phase 6 commit 77e660c1da34e8d74720241c6d514b85abf74fdf. Phase 7 isolated ARM64 build 2022 (1.0.21-phase7) passed the 124-test CI run 53127911526; its owner reported the app installs and video plays smoothly, with good UI/UX. The Phase 7 test-only package, storage and updater screen configuration are intentionally excluded from this production-compatible build.

This workflow reconstructs all approved production-source phases, checks their hashes and formatting, runs all 124 JVM tests, and assembles ARM64 and x86_64 APKs. It verifies both APKs' native entries against exact signed public build 2021 (same 46 native ELF payloads, required 16 KiB segment/ZIP alignment), and checks package identity, version, permissions, exported components, provider continuity, and removal of temporary signatures. The artifact is unsigned; no permanent signing credentials are used on the public runner.

After build approval and independent artifact verification, sign in the private repository with the existing permanent beta certificate and verify non-signature bytes and certificate continuity before retaining a private draft. Never publish this artifact as an OTA automatically. Prepare corresponding source including the pinned baseline, exact application tree, recipe, licenses and native rebuilding information before publication.

Physical ARM64 test feedback is positive for the isolated Phase 7 build. The production-compatible 2022 APK, in-place update/data preservation, extended screen-lock/ANR testing, x86_64 device runtime and Play Protect acceptance are not yet verified. The public beta/OTA remains at 2021 pending separate release approval.
