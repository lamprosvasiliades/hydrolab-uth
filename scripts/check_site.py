#!/usr/bin/env python3
"""Static SEO, Accessibility, JSON-LD, and Internal Link Auditor for HydroLab dist/."""

from __future__ import annotations

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

DIST = Path(__file__).resolve().parent.parent / "dist"


class PageAuditor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.title = ""
        self._in_title = False
        self.h1_count = 0
        self.meta_desc = ""
        self.canonical = ""
        self.hreflangs: set[str] = set()
        self.html_lang = ""
        self.imgs_missing_alt = 0
        self.internal_refs: list[str] = []
        self._in_jsonld = False
        self._jsonld_buf: list[str] = []
        self.jsonld_blocks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        ad = dict(attrs)
        if t == "html":
            self.html_lang = ad.get("lang") or ""
        elif t == "title":
            self._in_title = True
        elif t == "h1":
            self.h1_count += 1
        elif t == "meta" and (ad.get("name") or "").lower() == "description":
            self.meta_desc = (ad.get("content") or "").strip()
        elif t == "link":
            rel = (ad.get("rel") or "").lower()
            if rel == "canonical":
                self.canonical = ad.get("href") or ""
            elif rel == "alternate" and ad.get("hreflang"):
                self.hreflangs.add(ad["hreflang"] or "")
        elif t == "img":
            if "alt" not in ad:
                self.imgs_missing_alt += 1
            src = ad.get("src") or ""
            if src.startswith("/") and not src.startswith("//"):
                self.internal_refs.append(src)
        elif t == "source":
            srcset = ad.get("srcset") or ""
            if srcset.startswith("/") and not srcset.startswith("//"):
                self.internal_refs.append(srcset.split()[0])
        elif t == "a":
            href = ad.get("href") or ""
            if href.startswith("/") and not href.startswith("//"):
                self.internal_refs.append(href.split("#")[0].split("?")[0])
        elif t == "script" and (ad.get("type") or "").lower() == "application/ld+json":
            self._in_jsonld = True
            self._jsonld_buf = []

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
        if self._in_jsonld:
            self._jsonld_buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title":
            self._in_title = False
        elif t == "script" and self._in_jsonld:
            self._in_jsonld = False
            self.jsonld_blocks.append("".join(self._jsonld_buf))


import os

BASE_PATH = "/" + os.environ.get("BASE_PATH", "/").strip("/")
if BASE_PATH != "/":
    BASE_PATH = BASE_PATH + "/"


def resolve_dist_ref(ref: str) -> bool:
    if BASE_PATH != "/" and ref.startswith(BASE_PATH):
        ref = ref[len(BASE_PATH):]
    elif BASE_PATH != "/" and ref == BASE_PATH.rstrip("/"):
        ref = ""
    rel = ref.lstrip("/")
    if not rel:
        return (DIST / "index.html").exists()
    p = DIST / rel
    if p.is_file():
        return True
    if (p / "index.html").is_file():
        return True
    return False


def main() -> int:
    if not DIST.exists():
        print("ERROR: dist/ directory does not exist. Run `npm run build` first.")
        return 1

    errors: list[str] = []

    for req_file in ("sitemap-index.xml", "robots.txt", "favicon.svg"):
        if not (DIST / req_file).is_file():
            errors.append(f"Missing required dist file: {req_file}")

    html_files = sorted(DIST.rglob("*.html"))
    checked = 0
    jsonld_count = 0

    for html_path in html_files:
        rel_path = html_path.relative_to(DIST).as_posix()
        # Skip root redirect stub from full content page assertions
        if rel_path == "index.html":
            continue

        checked += 1
        auditor = PageAuditor()
        auditor.feed(html_path.read_text(encoding="utf-8"))

        if auditor.html_lang not in ("el", "en"):
            errors.append(f"{rel_path}: invalid <html lang='{auditor.html_lang}'>")
        if not auditor.title.strip():
            errors.append(f"{rel_path}: empty <title>")
        if not auditor.meta_desc:
            errors.append(f"{rel_path}: missing meta description")
        if not auditor.canonical:
            errors.append(f"{rel_path}: missing canonical link")
        if not {"el", "en"}.issubset(auditor.hreflangs):
            errors.append(f"{rel_path}: missing hreflang el/en tags ({auditor.hreflangs})")
        if auditor.h1_count != 1:
            errors.append(f"{rel_path}: expected 1 <h1>, found {auditor.h1_count}")
        if auditor.imgs_missing_alt > 0:
            errors.append(f"{rel_path}: {auditor.imgs_missing_alt} <img> missing alt attribute")
        if not auditor.jsonld_blocks:
            errors.append(f"{rel_path}: missing JSON-LD structured data")

        for raw_json in auditor.jsonld_blocks:
            try:
                parsed = json.loads(raw_json)
                if "@type" not in parsed:
                    errors.append(f"{rel_path}: JSON-LD missing @type")
                jsonld_count += 1
            except json.JSONDecodeError as exc:
                errors.append(f"{rel_path}: invalid JSON-LD ({exc})")

        for ref in set(auditor.internal_refs):
            if not resolve_dist_ref(ref):
                errors.append(f"{rel_path}: broken internal reference -> {ref}")

    print(f"Audited {checked} bilingual HTML pages, {jsonld_count} JSON-LD blocks, sitemap & robots.txt.")
    if errors:
        print(f"FAILED with {len(errors)} issue(s):")
        for e in errors[:30]:
            print(f"  - {e}")
        return 1

    print("PASS: All SEO, Accessibility, JSON-LD, and internal link checks succeeded!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
