#!/usr/bin/env python3
"""SlenderEngine cross-platform zero-dependency installer (Python 3 stdlib only).

Works on Linux, macOS, and Windows when neither curl nor wget is installed.
Enforces TLS 1.2+ HTTPS-only downloads, safe per-member archive extraction,
and SHA-256 verification.
"""
from __future__ import annotations

import hashlib
import http.client
import os
import platform
import shutil
import ssl
import stat
import tarfile
import tempfile
import urllib.parse
import zipfile
from pathlib import Path

DEFAULT_FEED = "https://slenderengine.com/releases/latest"
MAX_REDIRECTS = 5


def detect_platform() -> str:
    sys_name = platform.system()
    machine = platform.machine().lower()
    if sys_name == "Linux" and machine in ("x86_64", "amd64"):
        return "linux-x86_64"
    if sys_name == "Linux" and machine in ("aarch64", "arm64"):
        return "linux-aarch64"
    if sys_name == "Darwin" and machine in ("arm64", "aarch64"):
        return "macos-arm64"
    if sys_name == "Windows" and machine in ("amd64", "x86_64"):
        return "windows-x86_64"
    raise SystemExit(f"Unsupported platform: {sys_name} {machine}")


def download_https(url: str, dest: Path) -> None:
    """Download an HTTPS URL using TLS 1.2+ HTTPSConnection (strictly no http/file schemes)."""
    ctx = ssl.create_default_context()
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    current = url
    for _ in range(MAX_REDIRECTS + 1):
        parsed = urllib.parse.urlsplit(current)
        if parsed.scheme != "https" or not parsed.hostname:
            raise SystemExit(f"Refusing non-HTTPS URL: {current}")
        path = parsed.path or "/"
        if parsed.query:
            path = f"{path}?{parsed.query}"
        conn = http.client.HTTPSConnection(parsed.hostname, parsed.port or 443, timeout=60, context=ctx)
        try:
            conn.request("GET", path, headers={"User-Agent": "slenderengine-installer-py"})
            resp = conn.getresponse()
            if resp.status in (301, 302, 303, 307, 308):
                loc = resp.getheader("Location")
                resp.read()
                if not loc:
                    raise SystemExit(f"Redirect without Location header from {current}")
                current = urllib.parse.urljoin(current, loc)
                continue
            if resp.status != 200:
                raise SystemExit(f"HTTP {resp.status} downloading {current}")
            with dest.open("wb") as out:
                shutil.copyfileobj(resp, out, length=1024 * 1024)
            return
        finally:
            conn.close()
    raise SystemExit(f"Too many redirects downloading {url}")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_extract_tar(archive: Path, dest: Path) -> None:
    root = dest.resolve()
    with tarfile.open(archive, "r:*") as tf:
        for member in tf.getmembers():
            target = (root / member.name).resolve()
            if not target.is_relative_to(root):
                raise SystemExit(f"Refusing path traversal in tar archive: {member.name}")
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            elif member.isfile():
                target.parent.mkdir(parents=True, exist_ok=True)
                src = tf.extractfile(member)
                if src is not None:
                    with src, target.open("wb") as out:
                        shutil.copyfileobj(src, out, length=1024 * 1024)
                    target.chmod(member.mode & 0o755)


def safe_extract_zip(archive: Path, dest: Path) -> None:
    root = dest.resolve()
    with zipfile.ZipFile(archive, "r") as zf:
        for info in zf.infolist():
            target = (root / info.filename).resolve()
            if not target.is_relative_to(root):
                raise SystemExit(f"Refusing path traversal in zip archive: {info.filename}")
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info, "r") as src, target.open("wb") as out:
                    shutil.copyfileobj(src, out, length=1024 * 1024)


def main() -> int:
    feed = os.environ.get("SLENDER_FEED", DEFAULT_FEED).rstrip("/")
    plat = detect_platform()
    print(f"SlenderEngine Python Installer\n  Platform: {plat}\n  Feed:     {feed}")

    base_dir = Path(
        os.environ.get(
            "SLENDER_DATA_DIR",
            Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local/share")) / "slenderengine",
        )
    )
    target_dir = base_dir / "current"

    with tempfile.TemporaryDirectory(prefix="slender-install-") as td:
        work = Path(td)
        manifest = work / "install-manifest.txt"
        download_https(f"{feed}/install-manifest.txt", manifest)

        chosen = None
        for line in manifest.read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if len(parts) >= 3 and parts[0] == plat:
                chosen = (parts[1], parts[2].lower())
                break
        if not chosen:
            raise SystemExit(f"No entry for {plat} in install-manifest.txt")

        archive_name, expected_sha = chosen
        if "/" in archive_name or "\\" in archive_name or ".." in archive_name:
            raise SystemExit(f"Unsafe archive filename: {archive_name}")

        archive_path = work / archive_name
        print(f"  Downloading {archive_name} ...")
        download_https(f"{feed}/{archive_name}", archive_path)

        actual_sha = sha256_file(archive_path)
        if actual_sha != expected_sha:
            raise SystemExit(f"SHA-256 mismatch: expected {expected_sha}, got {actual_sha}")
        print(f"  SHA-256 verified: {actual_sha}")

        target_dir.mkdir(parents=True, exist_ok=True)
        if archive_name.endswith(".zip"):
            safe_extract_zip(archive_path, target_dir)
        else:
            safe_extract_tar(archive_path, target_dir)

    if os.name != "nt":
        bin_dir = Path(os.environ.get("SLENDER_BIN_DIR", Path.home() / ".local/bin"))
        bin_dir.mkdir(parents=True, exist_ok=True)
        for cand in (target_dir / "bin/slender", target_dir / "slender"):
            if cand.is_file():
                cand.chmod(cand.stat().st_mode | stat.S_IXUSR)
                link = bin_dir / "slender"
                if link.exists() or link.is_symlink():
                    link.unlink()
                link.symlink_to(cand)
                print(f"Installed launcher at {link}")
                break

    print(f"Installed SlenderEngine to {target_dir}")
    print("Next step: run 'slender launch --plan'.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
