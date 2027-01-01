#!/usr/bin/env python3
"""Create a side-by-side ARM64 device test APK using verified production native libraries.

Never reads permanent signing keys. The generated test key exists only in a temporary
directory; this artifact cannot replace the production/beta installation.
"""
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile

from package_unsigned import file_sha, native, output, signature, verify_elf
from verify_manifest import validate as validate_production

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source"
SDK = Path(os.environ["ANDROID_HOME"]) / "build-tools/35.0.1"
ANALYZER = Path(os.environ["ANDROID_HOME"]) / "cmdline-tools/latest/bin/apkanalyzer"
OUT = ROOT / "phase7-test"
ABI = "arm64-v8a"
PUBLIC_PACKAGE = "com.dhiyugata.nimivue.beta"
TEST_PACKAGE = "com.dhiyugata.nimivue.phase7"
VERSION = "1.0.21-phase7"
CODE = 2022
PUBLIC_SHA = "4f3fe139842ae4490e2be7e70e898c99028f34c1bc3ac93bfd4b9b3a384cb3e4"
PUBLIC_CERT = "9920ebb17fcad8b086b7f1d482c67d8878de7db69aacc4adfa37f2b76b45b33c"
PUBLIC_URL = "https://github.com/deshmukhabhi77/Nimivue/releases/download/nimivue-beta-2021/nimivue-arm64-v8a-beta.apk"
ANDROID = "{http://schemas.android.com/apk/res/android}"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def cert(apk):
    info = output("apksigner", "verify", "--verbose", "--print-certs", apk)
    signers = re.findall(r"(?m)^Signer #\d+ certificate SHA-256 digest: (\w+)$", info)
    assert len(signers) == 1, "Expected one APK signer"
    assert "Verified using v2 scheme (APK Signature Scheme v2): true" in info
    return signers[0]


def manifest(apk):
    return ET.fromstring(subprocess.check_output([str(ANALYZER), "manifest", "print", str(apk)], text=True))


def identity(apk):
    info = output("aapt", "dump", "badging", apk)
    first = info.splitlines()[0]
    assert all(s in first for s in (f"name='{TEST_PACKAGE}'", f"versionCode='{CODE}'", f"versionName='{VERSION}'")), first
    assert "application-label:'Nimivue Test'" in info.splitlines()
    assert "application-debuggable" not in info
    assert "native-code: 'arm64-v8a'" in info.splitlines()
    return info


def validate_test(apk, production):
    root = manifest(apk)
    assert root.get("package") == TEST_PACKAGE
    assert root.get(ANDROID + "versionCode") == str(CODE)
    assert root.get(ANDROID + "versionName") == VERSION
    assert not root.get(ANDROID + "sharedUserId"), "Test must not share an Android UID"
    # Validate the exact established production permission/exported-component policy,
    # translating only the intentionally isolated package identity and version.
    translated = copy.deepcopy(root)
    translated.set("package", PUBLIC_PACKAGE)
    translated.set(ANDROID + "versionCode", "2021")
    translated.set(ANDROID + "versionName", "1.0.20")
    for element in translated:
        name = element.get(ANDROID + "name", "")
        if name == TEST_PACKAGE + ".DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION":
            element.set(ANDROID + "name", PUBLIC_PACKAGE + ".DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION")
    expected = validate_production(production)
    observed = validate_production(translated)
    assert expected == observed, "Permissions or exported component set differs from live build"
    app = root.find("application")
    assert app is not None
    providers = {p.get(ANDROID + "authorities") for p in app.findall("provider")}
    assert None not in providers
    assert TEST_PACKAGE + ".provider" in providers
    assert all(PUBLIC_PACKAGE not in authority for authority in providers)
    production_providers = {p.get(ANDROID + "authorities") for p in production.find("application").findall("provider")}
    assert None not in production_providers
    assert providers.isdisjoint(production_providers), "Provider authorities must be isolated"
    return sorted(observed[0])


def main():
    OUT.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="phase7-test-") as temp:
        temp = Path(temp)
        previous = temp / "2021.apk"
        subprocess.run(["curl", "--fail", "--location", "--retry", "3", "--silent", "--show-error",
                        "-o", str(previous), PUBLIC_URL], check=True)
        assert previous.stat().st_size == 97221043 and file_sha(previous) == PUBLIC_SHA
        assert cert(previous) == PUBLIC_CERT
        production = manifest(previous)
        validate_production(production)
        candidates = list((SOURCE / "app/build/outputs/apk/preview").glob("app-arm64-v8a-preview*.apk"))
        assert len(candidates) == 1, candidates
        fresh = candidates[0]
        identity(fresh)
        validate_test(fresh, production)

        raw = temp / "raw.apk"
        expected = {}
        native_hashes = {}
        with zipfile.ZipFile(fresh) as new, zipfile.ZipFile(previous) as old, zipfile.ZipFile(raw, "w", allowZip64=False) as dst:
            native_names = native(new, ABI)
            assert native_names == native(old, ABI) and len(native_names) == 23
            assert new.read("assets/licenses/NOTICE.txt") == (SOURCE / "NOTICE").read_bytes()
            for entry in new.infolist():
                name = entry.filename
                if signature(name):
                    continue
                if name in native_names:
                    data = old.read(name)
                    verify_elf(data, 183)
                    entry = old.getinfo(name)
                    native_hashes[name] = digest(data)
                else:
                    data = new.read(entry)
                dst.writestr(entry, data)
                expected[name] = digest(data)

        aligned = temp / "aligned.apk"
        subprocess.run([str(SDK / "zipalign"), "-P", "16", "-f", "4", str(raw), str(aligned)], check=True)
        # Ephemeral test key only; do not upload keystore or expose its password.
        key = temp / "test.p12"
        password = secrets.token_hex(24)
        subprocess.run(["keytool", "-genkeypair", "-keystore", str(key),
                        "-storetype", "PKCS12", "-storepass", password, "-keypass", password,
                        "-alias", "phase7-test", "-keyalg", "RSA", "-keysize", "2048",
                        "-validity", "365", "-dname", "CN=Nimivue Phase 7 Test"], check=True)
        apk = OUT / "Nimivue-1.0.21-phase7-ARM64-TEST.apk"
        env = dict(os.environ, PHASE7_KEY_PASSWORD=password)
        subprocess.run([str(SDK / "apksigner"), "sign", "--ks", str(key), "--ks-key-alias", "phase7-test",
                        "--ks-pass", "env:PHASE7_KEY_PASSWORD", "--key-pass", "env:PHASE7_KEY_PASSWORD",
                        "--v4-signing-enabled", "false", "--out", str(apk), str(aligned)], check=True, env=env)
        signer = cert(apk)
        assert signer != PUBLIC_CERT
        subprocess.run([str(SDK / "zipalign"), "-c", "-P", "16", "4", str(apk)], check=True)
        identity(apk)
        permissions = validate_test(apk, production)
        with zipfile.ZipFile(apk) as finished:
            assert not finished.testzip(), "APK ZIP CRC check failed"
            assert native(finished, ABI) == set(native_hashes)
            found = {n: digest(finished.read(n)) for n in finished.namelist() if not signature(n)}
            assert found == expected, "Unexpected content change during signing"

        evidence = {
            "test_only": True, "package": TEST_PACKAGE, "version": VERSION, "version_code": CODE, "abi": ABI,
            "apk": apk.name, "apk_sha256": file_sha(apk), "apk_size": apk.stat().st_size,
            "signer_sha256": signer, "production_signer_sha256": PUBLIC_CERT,
            "native_baseline_apk_sha256": PUBLIC_SHA, "native_entries": native_hashes,
            "allowed_permissions": permissions, "ota_enabled": False,
            "debuggable": False, "zip_alignment": 16384,
            "source_commit": os.environ["GITHUB_SHA"], "device_tested": False,
        }
        (OUT / "VALIDATION.json").write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n")
        (OUT / "SHA256SUMS.txt").write_text(f"{file_sha(apk)}  {apk.name}\n")
        print(json.dumps(evidence, indent=2))
        print("PASS: isolated, test-signed ARM64 APK, native payload, manifest and alignment verified.")


if __name__ == "__main__":
    main()
