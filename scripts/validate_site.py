#!/usr/bin/env python3
"""Validate built Hugo static site for OWASP CSP hygiene, installer integrity, and agent readiness."""
from __future__ import annotations

import argparse
import sys
from html.parser import HTMLParser
from pathlib import Path


class CSPAndStructureAudit(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.inline_scripts: list[str] = []
        self.inline_styles: list[str] = []
        self.event_handlers: list[str] = []
        self.external_urls: list[str] = []
        self.abbr_tip_count = 0
        self.os_buttons: list[str] = []
        self._in_script_no_src = False
        self._in_style = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        for k, v in attrs:
            if k.lower().startswith("on"):
                self.event_handlers.append(f"<{tag} {k}=...>")
            if k.lower() == "style":
                self.inline_styles.append(f"<{tag} style=...>")
            if k.lower() in ("src", "href") and v and v.startswith(("http://", "//")):
                self.external_urls.append(f"<{tag} {k}={v}>")
        if tag == "script" and not attr_map.get("src"):
            self._in_script_no_src = True
        if tag == "style":
            self._in_style = True
        if tag == "abbr" and "tip" in (attr_map.get("class") or "").split():
            self.abbr_tip_count += 1
        if tag == "button" and attr_map.get("data-os"):
            self.os_buttons.append(str(attr_map["data-os"]))

    def handle_data(self, data: str) -> None:
        if self._in_script_no_src and data.strip():
            self.inline_scripts.append(data.strip()[:80])
        if self._in_style and data.strip():
            self.inline_styles.append(data.strip()[:80])

    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            self._in_script_no_src = False
        if tag == "style":
            self._in_style = False


def validate(public_dir: Path) -> list[str]:
    errors: list[str] = []
    required = [
        "index.html",
        "css/main.css",
        "js/installer.js",
        "install",
        "install.ps1",
        "install.py",
        "llms.txt",
        "install.md",
    ]
    for rel in required:
        p = public_dir / rel
        if not p.is_file() or p.stat().st_size == 0:
            errors.append(f"Missing or empty built asset: {rel}")

    idx = public_dir / "index.html"
    if idx.is_file():
        html = idx.read_text(encoding="utf-8")
        parser = CSPAndStructureAudit()
        parser.feed(html)
        if parser.inline_scripts:
            errors.append(f"CSP violation: inline <script> found: {parser.inline_scripts[:3]}")
        if parser.inline_styles:
            errors.append(f"CSP violation: inline style found: {parser.inline_styles[:3]}")
        if parser.event_handlers:
            errors.append(f"CSP violation: inline event handler found: {parser.event_handlers[:3]}")
        if parser.external_urls:
            errors.append(f"Insecure HTTP or protocol-relative URL found: {parser.external_urls[:3]}")
        if parser.abbr_tip_count < 15:
            errors.append(f"Expected >= 15 hover tooltip terms (<abbr class='tip'>), found {parser.abbr_tip_count}")
        if set(parser.os_buttons) != {"windows", "linux", "macos"}:
            errors.append(f"OS buttons must cover windows/linux/macos, found: {parser.os_buttons}")
        for needle in ("/llms.txt", "install.ps1", "install.py", "Gate 0", "Gate 6", "TL;DR"):
            if needle not in html:
                errors.append(f"index.html missing expected content: {needle}")
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--public-dir", default="public")
    args = ap.parse_args()
    errs = validate(Path(args.public_dir))
    if errs:
        for e in errs:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1
    print("PASS: Static site CSP hygiene, OS switchers, hover tooltips, installers, and agent llms.txt verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
