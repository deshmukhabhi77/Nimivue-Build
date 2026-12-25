#!/usr/bin/env python3
"""Reconstruct candidate source from a public, checksum-pinned archive."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tarfile
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source"
URL = "https://github.com/deshmukhabhi77/Nimivue/releases/download/nimivue-beta-2008/Nimivue-1.0.7-2008-Corresponding-Source-Candidate.zip"
SHA = "927e6cb4692a0613e3ad7e24b715927e9c93b247366626e3e8a4f40ab34d54de"
SENSITIVE = re.compile(r"(^|/)(\.git($|/)|\.env($|\.)|local\.properties$|google-services\.json$|acra\.properties$)|\.(jks|keystore|p12|pem|key)$", re.I)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def apply_stability_overlay(source):
    """Verify every input and output of the source-only 2012 rollback."""
    manifest = json.loads((ROOT / "overlay/stability-2012-manifest.json").read_text())
    patch = ROOT / "overlay/stability-2012.patch"
    for filename, row in manifest.items():
        rel = PurePosixPath(filename)
        assert not rel.is_absolute() and ".." not in rel.parts, filename
        assert filename == "NOTICE" or filename.startswith("app/src/"), filename
        assert not SENSITIVE.search(filename), filename
        target = source / filename
        assert target.resolve().is_relative_to(source.resolve()) and not target.is_symlink(), filename
        if row["before"] is None:
            assert not target.exists() and row["after"], filename
        else:
            assert target.is_file() and digest(target) == row["before"], filename
    stats = subprocess.check_output(["git", "apply", "--numstat", "-z", str(patch)], cwd=source)
    paths = {line.split(b"\t", 2)[2].decode() for line in stats.split(b"\0") if line}
    assert paths == set(manifest), "Patch paths differ from reviewed manifest"
    subprocess.run(["git", "apply", "--check", str(patch)], cwd=source, check=True)
    subprocess.run(["git", "apply", str(patch)], cwd=source, check=True)
    for filename, row in manifest.items():
        target = source / filename
        if row["after"] is None:
            assert not target.exists(), filename
        else:
            assert target.is_file() and not target.is_symlink() and digest(target) == row["after"], filename
    print("PASS: verified 2012 stability overlay, including Nimi Engine removal")


def prepare():
    assert not SOURCE.exists(), "Use a fresh workspace"
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        archive = tmp / "base.zip"
        subprocess.run(["curl", "--fail", "--location", "--retry", "3", "--silent", "--show-error", "-o", str(archive), URL], check=True)
        assert archive.stat().st_size == 309696656 and digest(archive) == SHA, "Invalid public source archive"
        with zipfile.ZipFile(archive) as z:
            with z.open("application/application-source-2008.tar.gz") as inp, (tmp / "app.tar.gz").open("wb") as out:
                shutil.copyfileobj(inp, out)
        with tarfile.open(tmp / "app.tar.gz", "r:gz") as t:
            members = t.getmembers()
            for m in members:
                p = PurePosixPath(m.name)
                assert not p.is_absolute() and ".." not in p.parts and p.parts[0] == "nimivue-1.0.7", m.name
                assert m.isfile() or m.isdir(), "Unexpected archive entry: " + m.name
                assert not SENSITIVE.search(m.name), "Sensitive filename in source archive"
            t.extractall(tmp, filter="data")
        shutil.move(str(tmp / "nimivue-1.0.7"), SOURCE)
    subprocess.run(["git", "init", "-q"], cwd=SOURCE, check=True)
    manifest = json.loads((ROOT / "overlay/manifest.json").read_text())
    for filename, row in manifest.items():
        target = SOURCE / filename
        assert target.resolve().is_relative_to(SOURCE.resolve()), filename
        if row["before"] is None:
            assert not target.exists() and row["after"], filename
        else:
            assert digest(target) == row["before"], filename
    patch = ROOT / "overlay/security.patch"
    subprocess.run(["git", "apply", "--check", str(patch)], cwd=SOURCE, check=True)
    subprocess.run(["git", "apply", str(patch)], cwd=SOURCE, check=True)
    for filename, row in manifest.items():
        target = SOURCE / filename
        if row["after"] is None:
            target.unlink()
        else:
            assert digest(target) == row["after"], filename
    apply_stability_overlay(SOURCE)
    (SOURCE / "scripts").mkdir(exist_ok=True)
    shutil.copyfile(ROOT / "checks/installer_security_test.py", SOURCE / "scripts/installer_security_test.py")
    subprocess.run(["python3", "scripts/installer_security_test.py", "-v"], cwd=SOURCE, check=True)
    subprocess.run(["python3", str(ROOT / "checks/branding_test.py"), str(SOURCE), "-v"], check=True)
    subprocess.run(["git", "add", "-A"], cwd=SOURCE, check=True)
    subprocess.run(["git", "-c", "user.name=Nimivue Public Build", "-c", "user.email=build@localhost", "commit", "-qm", "Verified public source and security overlay"], cwd=SOURCE, check=True)
    print("PASS: checksum-pinned public source, verified security and branding overlay paths, static security checks; no private history.")


if __name__ == "__main__":
    prepare()
