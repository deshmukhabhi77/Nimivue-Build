#!/usr/bin/env python3
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import zipfile
import os
import xml.etree.ElementTree as ET

from verify_manifest import validate as validate_2021
from verify_phase8_manifest import validate as validate_2022

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source"
SDK = Path(os.environ["ANDROID_HOME"]) / "build-tools/35.0.1"
OUT = ROOT / "unsigned"
BASE = "https://github.com/deshmukhabhi77/Nimivue/releases/download/nimivue-beta-2021/"
PRIOR = {
    "arm64-v8a": ("4f3fe139842ae4490e2be7e70e898c99028f34c1bc3ac93bfd4b9b3a384cb3e4", 97221043, 183),
    "x86_64": ("5059be4df9bce72631eb0db9e8723fb052374c9b710a75de10478601d793a27d", 107964782, 62),
}
CERT = "9920ebb17fcad8b086b7f1d482c67d8878de7db69aacc4adfa37f2b76b45b33c"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def signature(name):
    upper = name.upper()
    return upper == "META-INF/MANIFEST.MF" or bool(re.fullmatch(r"META-INF/(?:[^/]+\.(?:SF|RSA|DSA|EC)|SIG-[^/]+)", upper))


def names(z):
    n = z.namelist()
    assert len(n) == len(set(n)), "Duplicate zip entries"
    return set(n)


def native(z, abi):
    n = {x for x in names(z) if x.startswith("lib/") and x.endswith(".so")}
    assert n and all(re.fullmatch(r"lib/" + re.escape(abi) + r"/[^/]+\.so", x) for x in n)
    return n


def verify_elf(data, machine):
    assert data[:6] == b"\x7fELF\x02\x01" and struct.unpack_from("<H", data, 18)[0] == machine
    phoff = struct.unpack_from("<Q", data, 32)[0]
    entsize, count = struct.unpack_from("<HH", data, 54)
    assert entsize >= 56 and count
    loads = 0
    for i in range(count):
        typ, flags, offset, vaddr, _, _, _, align = struct.unpack_from("<IIQQQQQQ", data, phoff + i * entsize)
        if typ == 1:
            loads += 1
            assert align >= 16384 and (vaddr - offset) % 16384 == 0
            assert flags & 3 != 3, "Writable/executable native segment"
    assert loads


def output(tool, *args):
    return subprocess.check_output([str(SDK / tool), *map(str, args)], text=True)


def identity(apk, abi, version, code):
    info = output("aapt", "dump", "badging", apk)
    assert all(x in info.splitlines()[0] for x in ("name='com.dhiyugata.nimivue.beta'", f"versionCode='{code}'", f"versionName='{version}'"))
    assert "application-label:'Nimivue'" in info.splitlines()
    assert not re.search(r"(?m)^application-debuggable", info)
    actual = set(re.findall(r"'([^']+)'", next(x for x in info.splitlines() if x.startswith("native-code:"))))
    assert actual == {abi}
    return info


def apk_manifest(apk):
    analyzer = Path(os.environ["ANDROID_HOME"]) / "cmdline-tools/latest/bin/apkanalyzer"
    return ET.fromstring(subprocess.check_output([str(analyzer), "manifest", "print", str(apk)], text=True))


def validate_continuity(old, new, baseline):
    android = "{http://schemas.android.com/apk/res/android}"
    assert validate_2022(new) == baseline, "Unexpected permission or exported-component change"
    assert old.get("package") == new.get("package") == "com.dhiyugata.nimivue.beta"
    assert old.get(android + "sharedUserId") == new.get(android + "sharedUserId")
    def providers(root):
        return {p.get(android + "authorities") for p in root.find("application").findall("provider")}
    assert providers(old) == providers(new), "Provider identity changed"


def package():
    OUT.mkdir(exist_ok=False)
    evidence = {
        "version": "1.0.21", "version_code": 2022, "signed": False,
        "package": "com.dhiyugata.nimivue.beta", "native_entries": [], "packages": [],
        "public_build_commit": os.environ["GITHUB_SHA"],
        "native_baseline": {abi: values[0] for abi, values in PRIOR.items()},
        "native_baseline_version": 2021, "tests_passed": 124,
        "phase7_isolated_arm64_initial_user_test": "passed as reported by owner",
        "in_place_update_tested": False, "x86_64_device_tested": False,
    }
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        for abi, (digest, size, machine) in PRIOR.items():
            filename = f"nimivue-{abi}-beta.apk"
            previous = temp / filename
            subprocess.run(["curl", "--fail", "--location", "--retry", "3", "--silent", "--show-error", "-o", str(previous), BASE + filename], check=True)
            assert previous.stat().st_size == size and file_sha(previous) == digest
            cert = output("apksigner", "verify", "--print-certs", previous)
            assert re.findall(r"(?m)^Signer #\d+ certificate SHA-256 digest: (\w+)$", cert) == [CERT]
            identity(previous, abi, "1.0.20", 2021)
            old_manifest = apk_manifest(previous)
            security_baseline = validate_2021(old_manifest)
            candidates = list((SOURCE / "app/build/outputs/apk/preview").glob(f"app-{abi}-preview*.apk"))
            assert len(candidates) == 1, candidates
            fresh = candidates[0]
            info = identity(fresh, abi, "1.0.21", 2022)
            validate_continuity(old_manifest, apk_manifest(fresh), security_baseline)
            assert "android.permission.UPDATE_PACKAGES_WITHOUT_USER_ACTION" not in info
            manifest = output("aapt", "dump", "xmltree", fresh, "AndroidManifest.xml")
            assert "rikka.shizuku.ShizukuProvider" not in manifest
            raw = temp / f"{abi}-raw.apk"
            expected = {}
            with zipfile.ZipFile(fresh) as src, zipfile.ZipFile(previous) as old, zipfile.ZipFile(raw, "w", allowZip64=False) as dst:
                native_names = native(src, abi)
                assert native_names == native(old, abi) and len(native_names) == 23
                assert src.read("assets/licenses/NOTICE.txt") == (SOURCE / "NOTICE").read_bytes()
                for entry in src.infolist():
                    name = entry.filename
                    if signature(name):
                        continue
                    if name in native_names:
                        data = old.read(name)
                        verify_elf(data, machine)
                        entry = old.getinfo(name)
                        evidence["native_entries"].append({"abi": abi, "entry": name, "sha256": sha(data)})
                    else:
                        data = src.read(entry)
                    dst.writestr(entry, data)
                    expected[name] = sha(data)
            apk = OUT / f"nimivue-{abi}-unsigned.apk"
            subprocess.run([str(SDK / "zipalign"), "-P", "16", "-f", "4", str(raw), str(apk)], check=True)
            subprocess.run([str(SDK / "zipalign"), "-c", "-P", "16", "4", str(apk)], check=True)
            with zipfile.ZipFile(apk) as z:
                assert {name: sha(z.read(name)) for name in names(z)} == expected
                assert not any(signature(n) for n in names(z))
            # Rebuilding the ZIP strips APK v2/v3 blocks; verify no signer is present.
            unsigned = subprocess.run([str(SDK / "apksigner"), "verify", str(apk)], capture_output=True)
            assert unsigned.returncode != 0, "Signed APK must never be uploaded"
            identity(apk, abi, "1.0.21", 2022)
            validate_continuity(old_manifest, apk_manifest(apk), security_baseline)
            evidence["packages"].append({"filename": apk.name, "sha256": file_sha(apk), "size": apk.stat().st_size})
    assert len(evidence["native_entries"]) == 46 and len({x["entry"] for x in evidence["native_entries"]}) == 46
    (OUT / "VALIDATION.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print("PASS: two unsigned aligned APKs; 46 native entries verified.")


if __name__ == "__main__":
    package()
