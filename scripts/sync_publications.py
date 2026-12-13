#!/usr/bin/env python3
"""HydroLab Weekly Publications & Research Updates Sync Pipeline.

Multi-source harvester with graceful fallback, DOI + fuzzy deduplication,
multi-author lab linking, and manual-override protection.

Sources supported:
  1. OpenAlex API (primary, optional OPENALEX_API_KEY env var + polite mailto)
  2. ORCID Public API (primary, zero-auth JSON)
  3. Crossref API (enrichment + polite fallback for members without ORCID works)
  4. Scopus API (optional, activated when ELSEVIER_API_KEY env var is set)
  5. Google Scholar (optional safe fallback with CAPTCHA/rate-limit guard)
  6. Personal Websites / RSS / JSON endpoints (optional research program checker)

Usage:
  python3 scripts/sync_publications.py --dry-run
  python3 scripts/sync_publications.py --write --summary-file /tmp/sync_summary.md
"""

from __future__ import annotations

import argparse
import difflib
import json
import logging
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
MEMBERS_FILE = ROOT_DIR / "data" / "members.json"
PUBS_FILE = ROOT_DIR / "data" / "publications.json"
OVERRIDES_FILE = ROOT_DIR / "data" / "manual_overrides.json"
DISCOVERED_FILE = ROOT_DIR / "data" / "discovered_updates.json"

CONTACT_EMAIL = os.environ.get("HYDROLAB_CONTACT_EMAIL", "hydrolab@uth.gr")
USER_AGENT = f"HydroLab-UTH-Sync/1.0 (https://hydrolab.civ.uth.gr; mailto:{CONTACT_EMAIL})"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("hydrolab.sync")

# Fields that are preserved from existing publications.json if already hand-edited
PRESERVED_MANUAL_FIELDS = ("featured", "projectIds", "pdfUrl")

OPEN_ACCESS_VENUES = (
    "water",
    "hydrology",
    "climate",
    "sustainability",
    "applied sciences",
    "remote sensing",
    "earth",
    "frontiers",
    "natural hazards and earth system",
    "environmental sciences proceedings",
    "environmental and earth sciences proceedings",
    "hydrology and earth system sciences",
    "mdpi",
)


@dataclass
class SourceStats:
    name: str
    status: str = "ok"
    fetched: int = 0
    warnings: list[str] = field(default_factory=list)


class LightweightLinkParser(HTMLParser):
    """Extracts headings and links from a member's personal/department webpage."""

    def __init__(self) -> None:
        super().__init__()
        self._in_tag: str | None = None
        self._href: str = ""
        self._buf: list[str] = []
        self.links: list[tuple[str, str]] = []
        self.headings: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t == "a":
            self._in_tag = "a"
            self._href = dict(attrs).get("href") or ""
            self._buf = []
        elif t in ("h2", "h3", "h4"):
            self._in_tag = t
            self._buf = []

    def handle_data(self, data: str) -> None:
        if self._in_tag:
            self._buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        if self._in_tag and tag.lower() == self._in_tag:
            text = re.sub(r"\s+", " ", "".join(self._buf)).strip()
            if text:
                if self._in_tag == "a" and self._href:
                    self.links.append((text, self._href))
                elif self._in_tag in ("h2", "h3", "h4"):
                    self.headings.append(text)
            self._in_tag = None
            self._href = ""
            self._buf = []


# ---------------------------------------------------------------------------
# Normalization & Classification Helpers
# ---------------------------------------------------------------------------


def normalize_doi(doi: str | None) -> str:
    if not doi:
        return ""
    cleaned = re.sub(r"^https?://(dx\.)?doi\.org/", "", doi.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"^doi:\s*", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip().lower().rstrip(".")


def normalize_text(text: str | None) -> str:
    if not text:
        return ""
    nfkd = unicodedata.normalize("NFKD", text)
    ascii_like = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", ascii_like.lower()).strip()


def titles_fuzzy_match(title_a: str, year_a: int, title_b: str, year_b: int, threshold: float = 0.88) -> bool:
    if abs(year_a - year_b) > 1:
        return False
    na = normalize_text(title_a)
    nb = normalize_text(title_b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    if min(len(na), len(nb)) < 15:
        return False
    return difflib.SequenceMatcher(None, na, nb).ratio() >= threshold


def map_publication_type(raw_type: str | None) -> str:
    t = (raw_type or "").lower()
    if any(k in t for k in ("conference", "proceeding", "symposium", "meeting")):
        return "conference"
    if any(k in t for k in ("book", "chapter", "monograph", "edited-book")):
        return "book"
    if any(k in t for k in ("dissertation", "thesis")):
        return "thesis"
    if any(k in t for k in ("report", "dataset", "preprint", "other", "working-paper")):
        return "report"
    return "journal"


def classify_topics(title: str, venue: str = "") -> list[str]:
    text = f"{title} {venue}".lower()
    topics: list[str] = []
    rules = [
        ("Floods & Extremes", ("flood", "pluvial", "inundation", "flash flood", "extreme rainfall", "rainfall", "storm", "hazard")),
        ("Drought & Water Scarcity", ("drought", "arid", "desertification", "fire weather", "water scarcity")),
        ("Groundwater & Water Quality", ("groundwater", "aquifer", "nitrate", "seawater", "salin", "drastic", "modflow", "karla", "almyros")),
        ("Climate Change", ("climate", "cordex", "warming", "emission", "nonstationar")),
        ("GIS & Remote Sensing", ("remote sensing", "satellite", "gis", "radar", "spatial", "sentinel", "modis", "ndvi")),
        ("Integrated Water Management", ("management", "irrigation", "agricultural", "distribution", "water supply", "reservoir", "hydro-economic", "nexus", "multicriteria")),
        ("Hydrological Modelling", ("model", "simulation", "hydrodynamic", "uthbal", "hydraulic", "stochastic", "machine learning")),
    ]
    for label, keywords in rules:
        if any(k in text for k in keywords):
            topics.append(label)
    return topics[:3] or ["Hydrological Modelling"]


def detect_open_access(venue: str, explicit_oa: bool = False) -> bool:
    if explicit_oa:
        return True
    v = (venue or "").lower()
    return any(tok in v for tok in OPEN_ACCESS_VENUES)


def match_member_slugs(authors: list[str], members: list[dict[str, Any]], seed_slugs: list[str] | None = None) -> list[str]:
    found: list[str] = list(dict.fromkeys(seed_slugs or []))
    norm_authors = [normalize_text(a) for a in authors]
    for m in members:
        slug = m["slug"]
        if slug in found:
            continue
        variants = m.get("name_variants") or [m["name"]]
        last_name = normalize_text(m["name"].split()[-1])
        first_initial = normalize_text(m["name"].split()[0])[:1]
        for na in norm_authors:
            if any(normalize_text(v) == na for v in variants):
                found.append(slug)
                break
            if last_name and len(last_name) >= 4 and last_name in na.split():
                # Guard against false positive on shared surname by checking first initial if present
                tokens = [tok for tok in na.split() if tok != last_name]
                if not tokens or any(tok.startswith(first_initial) for tok in tokens):
                    found.append(slug)
                    break
    return found


def make_publication_id(title: str, year: int, doi: str = "") -> str:
    slug_base = re.sub(r"[^a-z0-9]+", "-", normalize_text(title)).strip("-")[:44] or "publication"
    suffix = re.sub(r"[^a-z0-9]+", "", doi.lower())[-6:] if doi else ""
    return f"{year}-{slug_base}-{suffix}" if suffix else f"{year}-{slug_base}"


# ---------------------------------------------------------------------------
# HTTP Client with Timeout & Retry
# ---------------------------------------------------------------------------


def http_get_text(
    url: str,
    headers: dict[str, str] | None = None,
    timeout: int = 15,
    retries: int = 2,
) -> tuple[int, str]:
    req_headers = {"User-Agent": USER_AGENT}
    if headers:
        req_headers.update(headers)
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=req_headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.status, resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(1.5 * (attempt + 1))
                last_err = exc
                continue
            raise
        except Exception as exc:
            if attempt < retries:
                time.sleep(1.0 * (attempt + 1))
                last_err = exc
                continue
            raise
    if last_err:
        raise last_err
    raise RuntimeError(f"Failed to fetch {url}")


def http_get_json(url: str, headers: dict[str, str] | None = None, timeout: int = 15) -> Any:
    h = {"Accept": "application/json"}
    if headers:
        h.update(headers)
    _, body = http_get_text(url, headers=h, timeout=timeout)
    return json.loads(body)


# ---------------------------------------------------------------------------
# Harvesters (OpenAlex, ORCID, Crossref, Scopus, Google Scholar, Personal Site)
# ---------------------------------------------------------------------------


def harvest_openalex(members: list[dict[str, Any]], stats: SourceStats) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    api_key = os.environ.get("OPENALEX_API_KEY", "").strip()

    for m in members:
        oa_id = (m.get("openalex_author_id") or "").strip()
        orcid = (m.get("orcid_id") or "").strip()
        if not oa_id and not orcid:
            continue

        filt = f"author.id:{oa_id}" if oa_id else f"author.orcid:https://orcid.org/{orcid}"
        params = {
            "filter": filt,
            "per-page": "100",
            "sort": "publication_year:desc",
            "mailto": CONTACT_EMAIL,
        }
        if api_key:
            params["api_key"] = api_key

        url = f"https://api.openalex.org/works?{urllib.parse.urlencode(params)}"
        try:
            data = http_get_json(url, timeout=15)
            for w in data.get("results") or []:
                title = (w.get("display_name") or w.get("title") or "").strip()
                year = w.get("publication_year")
                if not title or not isinstance(year, int) or year < 1990 or year > 2035:
                    continue
                doi = normalize_doi(w.get("doi"))
                loc = w.get("primary_location") or {}
                source_obj = loc.get("source") or {}
                venue = (source_obj.get("display_name") or "").strip()
                authors = [
                    (auth.get("author") or {}).get("display_name", "").strip()
                    for auth in (w.get("authorships") or [])
                    if (auth.get("author") or {}).get("display_name")
                ]
                oa_info = w.get("open_access") or {}
                biblio = w.get("biblio") or {}
                pages = ""
                if biblio.get("first_page"):
                    pages = (
                        f"{biblio['first_page']}-{biblio['last_page']}"
                        if biblio.get("last_page") and biblio["last_page"] != biblio["first_page"]
                        else str(biblio["first_page"])
                    )
                results.append(
                    {
                        "title": re.sub(r"\s+", " ", title).rstrip("."),
                        "authors": authors or [m["name"]],
                        "memberSlugs": [m["slug"]],
                        "year": year,
                        "venue": venue,
                        "type": map_publication_type(w.get("type")),
                        "doi": doi,
                        "url": f"https://doi.org/{doi}" if doi else (loc.get("landing_page_url") or ""),
                        "pdfUrl": oa_info.get("oa_url") or "",
                        "openAccess": detect_open_access(venue, bool(oa_info.get("is_oa"))),
                        "topics": classify_topics(title, venue),
                        "projectIds": [],
                        "featured": False,
                        "citations": int(w["cited_by_count"]) if isinstance(w.get("cited_by_count"), int) else None,
                        "volume": str(biblio.get("volume") or ""),
                        "issue": str(biblio.get("issue") or ""),
                        "pages": pages,
                        "source": "openalex",
                    }
                )
            stats.fetched += len(data.get("results") or [])
        except urllib.error.HTTPError as exc:
            msg = f"OpenAlex HTTP {exc.code} for {m['slug']} (graceful fallback active)"
            logger.warning(msg)
            stats.warnings.append(msg)
            if exc.code == 429:
                stats.status = "rate_limited_fallback"
                break
        except Exception as exc:
            msg = f"OpenAlex error for {m['slug']}: {exc}"
            logger.warning(msg)
            stats.warnings.append(msg)
            stats.status = "partial"

    return results


def harvest_orcid(members: list[dict[str, Any]], stats: SourceStats) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for m in members:
        orcid = (m.get("orcid_id") or "").strip()
        if not orcid:
            continue
        url = f"https://pub.orcid.org/v3.0/{orcid}/works"
        try:
            data = http_get_json(url, timeout=15)
            groups = data.get("group") or []
            for g in groups:
                summaries = g.get("work-summary") or []
                if not summaries:
                    continue
                s = summaries[0]
                title = (((s.get("title") or {}).get("title") or {}).get("value") or "").strip()
                if not title or len(title) < 5:
                    continue
                y_raw = ((s.get("publication-date") or {}).get("year") or {}).get("value")
                if not y_raw or not str(y_raw).isdigit():
                    continue
                year = int(y_raw)
                if year < 1990 or year > 2035:
                    continue
                venue = ((s.get("journal-title") or {}).get("value") or "").strip()
                doi = ""
                for ext in (g.get("external-ids") or {}).get("external-id") or []:
                    if (ext.get("external-id-type") or "").lower() == "doi":
                        doi = normalize_doi(ext.get("external-id-value"))
                        break
                ext_url = ((s.get("url") or {}).get("value") or "").strip()
                results.append(
                    {
                        "title": re.sub(r"\s+", " ", title).rstrip("."),
                        "authors": [m["name"]],
                        "memberSlugs": [m["slug"]],
                        "year": year,
                        "venue": venue,
                        "type": map_publication_type(s.get("type")),
                        "doi": doi,
                        "url": f"https://doi.org/{doi}" if doi else ext_url,
                        "pdfUrl": "",
                        "openAccess": detect_open_access(venue),
                        "topics": classify_topics(title, venue),
                        "projectIds": [],
                        "featured": False,
                        "citations": None,
                        "volume": "",
                        "issue": "",
                        "pages": "",
                        "source": "orcid",
                    }
                )
            stats.fetched += len(groups)
            logger.info("ORCID %-24s -> %d works", m["slug"], len(groups))
        except Exception as exc:
            msg = f"ORCID error for {m['slug']}: {exc}"
            logger.warning(msg)
            stats.warnings.append(msg)
            stats.status = "partial"
    return results


def harvest_crossref_fallback(
    members: list[dict[str, Any]],
    covered_slugs: set[str],
    stats: SourceStats,
) -> list[dict[str, Any]]:
    """Queries Crossref polite pool for senior members with 0 works returned by ORCID/OpenAlex."""
    results: list[dict[str, Any]] = []
    for m in members:
        if m["slug"] in covered_slugs or m.get("category") == "phd":
            continue
        query_name = urllib.parse.quote(m["name"])
        url = f"https://api.crossref.org/works?query.author={query_name}&rows=45&mailto={urllib.parse.quote(CONTACT_EMAIL)}"
        try:
            data = http_get_json(url, timeout=15)
            last_norm = normalize_text(m["name"].split()[-1])
            first_initial = normalize_text(m["name"].split()[0])[:1]
            count = 0
            for item in (data.get("message") or {}).get("items") or []:
                authors_raw = item.get("author") or []
                authors = [
                    f"{a.get('given', '')} {a.get('family', '')}".strip()
                    for a in authors_raw
                    if a.get("family")
                ]
                def _is_same_author(a: dict[str, Any]) -> bool:
                    fam = normalize_text(a.get("family"))
                    giv = normalize_text(a.get("given"))
                    return fam == last_norm and (not giv or giv.startswith(first_initial))

                if not any(_is_same_author(a) for a in authors_raw):
                    continue
                title = ((item.get("title") or [""])[0] or "").strip()
                if not title:
                    continue
                dp = (
                    item.get("published-print")
                    or item.get("published-online")
                    or item.get("issued")
                    or {}
                ).get("date-parts", [[None]])[0]
                year = dp[0] if dp and dp[0] else None
                if not isinstance(year, int) or year < 1990 or year > 2035:
                    continue
                venue = ((item.get("container-title") or [""])[0] or "").strip()
                doi = normalize_doi(item.get("DOI"))
                results.append(
                    {
                        "title": re.sub(r"\s+", " ", title).rstrip("."),
                        "authors": authors or [m["name"]],
                        "memberSlugs": [m["slug"]],
                        "year": year,
                        "venue": venue,
                        "type": map_publication_type(item.get("type")),
                        "doi": doi,
                        "url": f"https://doi.org/{doi}" if doi else (item.get("URL") or ""),
                        "pdfUrl": "",
                        "openAccess": detect_open_access(venue),
                        "topics": classify_topics(title, venue),
                        "projectIds": [],
                        "featured": False,
                        "citations": int(item["is-referenced-by-count"])
                        if isinstance(item.get("is-referenced-by-count"), int)
                        else None,
                        "volume": str(item.get("volume") or ""),
                        "issue": str(item.get("issue") or ""),
                        "pages": str(item.get("page") or ""),
                        "source": "crossref",
                    }
                )
                count += 1
            stats.fetched += count
            logger.info("Crossref fallback %-14s -> %d works", m["slug"], count)
        except Exception as exc:
            msg = f"Crossref fallback error for {m['slug']}: {exc}"
            logger.warning(msg)
            stats.warnings.append(msg)
            stats.status = "partial"
    return results


def harvest_scopus(members: list[dict[str, Any]], stats: SourceStats) -> list[dict[str, Any]]:
    api_key = os.environ.get("ELSEVIER_API_KEY", "").strip()
    if not api_key:
        stats.status = "skipped (ELSEVIER_API_KEY not configured)"
        return []

    results: list[dict[str, Any]] = []
    headers = {"X-ELS-APIKey": api_key, "Accept": "application/json"}
    for m in members:
        scopus_id = (m.get("scopus_author_id") or "").strip()
        if not scopus_id:
            continue
        query = urllib.parse.quote(f"AU-ID({scopus_id})")
        url = f"https://api.elsevier.com/content/search/scopus?query={query}&count=50&sort=coverDate"
        try:
            data = http_get_json(url, headers=headers, timeout=15)
            entries = (data.get("search-results") or {}).get("entry") or []
            for e in entries:
                title = (e.get("dc:title") or "").strip()
                cover_date = (e.get("prism:coverDate") or "")[:4]
                if not title or not cover_date.isdigit():
                    continue
                year = int(cover_date)
                doi = normalize_doi(e.get("prism:doi"))
                venue = (e.get("prism:publicationName") or "").strip()
                creator = (e.get("dc:creator") or m["name"]).strip()
                results.append(
                    {
                        "title": re.sub(r"\s+", " ", title).rstrip("."),
                        "authors": [creator],
                        "memberSlugs": [m["slug"]],
                        "year": year,
                        "venue": venue,
                        "type": map_publication_type(e.get("subtypeDescription") or e.get("prism:aggregationType")),
                        "doi": doi,
                        "url": f"https://doi.org/{doi}" if doi else "",
                        "pdfUrl": "",
                        "openAccess": detect_open_access(venue, str(e.get("openaccess") or "") == "1"),
                        "topics": classify_topics(title, venue),
                        "projectIds": [],
                        "featured": False,
                        "citations": int(e["citedby-count"]) if str(e.get("citedby-count", "")).isdigit() else None,
                        "volume": str(e.get("prism:volume") or ""),
                        "issue": str(e.get("prism:issueIdentifier") or ""),
                        "pages": str(e.get("prism:pageRange") or ""),
                        "source": "scopus",
                    }
                )
            stats.fetched += len(entries)
            logger.info("Scopus %-24s -> %d works", m["slug"], len(entries))
        except Exception as exc:
            msg = f"Scopus error for {m['slug']}: {exc}"
            logger.warning(msg)
            stats.warnings.append(msg)
            stats.status = "partial"
    return results


def harvest_google_scholar(members: list[dict[str, Any]], enabled: bool, stats: SourceStats) -> list[dict[str, Any]]:
    """Safe Google Scholar fallback that never fails the workflow on CAPTCHA or 429."""
    if not enabled:
        stats.status = "disabled (pass --include-scholar to enable)"
        return []

    results: list[dict[str, Any]] = []
    for m in members:
        gs_id = (m.get("google_scholar_id") or "").strip()
        if not gs_id:
            continue
        url = f"https://scholar.google.com/citations?user={urllib.parse.quote(gs_id)}&hl=en&pagesize=30&sortby=pubdate"
        try:
            _, html = http_get_text(
                url,
                headers={"Accept-Language": "en-US,en;q=0.9"},
                timeout=12,
                retries=0,
            )
            if "captcha" in html.lower() or "unusual traffic" in html.lower() or "sorry/index" in html.lower():
                msg = f"Google Scholar CAPTCHA/rate-limit detected for {m['slug']}; skipping cleanly."
                logger.warning(msg)
                stats.warnings.append(msg)
                stats.status = "captcha_skipped"
                break

            rows = re.findall(r'<tr class="gsc_a_tr">(.*?)</tr>', html, re.S)
            for row in rows:
                t_m = re.search(r'class="gsc_a_at"[^>]*>(.*?)</a>', row, re.S)
                y_m = re.search(r'class="gsc_a_h gsc_a_hc gs_ibl"[^>]*>(\d{4})<', row)
                grays = re.findall(r'<div class="gs_gray">(.*?)</div>', row, re.S)
                if not t_m or not y_m:
                    continue
                title = re.sub(r"<[^>]+>", "", t_m.group(1)).strip()
                year = int(y_m.group(1))
                authors_str = re.sub(r"<[^>]+>", "", grays[0]).strip() if len(grays) > 0 else m["name"]
                venue = re.sub(r"<[^>]+>", "", grays[1]).strip() if len(grays) > 1 else ""
                venue = re.sub(r",?\s*\d{4}\s*$", "", venue).strip()
                authors = [a.strip() for a in authors_str.split(",") if a.strip() and a.strip() != "..."]
                results.append(
                    {
                        "title": re.sub(r"\s+", " ", title).rstrip("."),
                        "authors": authors or [m["name"]],
                        "memberSlugs": [m["slug"]],
                        "year": year,
                        "venue": venue,
                        "type": map_publication_type(venue),
                        "doi": "",
                        "url": "",
                        "pdfUrl": "",
                        "openAccess": detect_open_access(venue),
                        "topics": classify_topics(title, venue),
                        "projectIds": [],
                        "featured": False,
                        "citations": None,
                        "volume": "",
                        "issue": "",
                        "pages": "",
                        "source": "google_scholar",
                    }
                )
            stats.fetched += len(rows)
            time.sleep(2.0)
        except Exception as exc:
            msg = f"Google Scholar fallback skipped for {m['slug']}: {exc}"
            logger.warning(msg)
            stats.warnings.append(msg)
            stats.status = "skipped_on_error"
            break
    return results


def check_personal_websites(members: list[dict[str, Any]], stats: SourceStats) -> list[dict[str, Any]]:
    """Checks optional JSON/RSS endpoints or lightweight HTML pages for new research programs."""
    discoveries: list[dict[str, Any]] = []
    keywords = ("project", "program", "horizon", "erasmus", "cost", "grant", "έργο", "πρόγραμμα", "χρηματοδότηση")

    for m in members:
        cfg = m.get("personal_site_config") or {}
        json_url = (cfg.get("json_url") or "").strip()
        rss_url = (cfg.get("rss_url") or "").strip()
        page_url = (m.get("personal_website_url") or "").strip()

        # 1. Structured JSON feed (preferred)
        if json_url:
            try:
                data = http_get_json(json_url, timeout=10)
                items = data if isinstance(data, list) else data.get("projects") or data.get("items") or []
                for it in items[:20]:
                    if isinstance(it, dict) and it.get("title"):
                        discoveries.append(
                            {
                                "memberSlug": m["slug"],
                                "sourceUrl": json_url,
                                "kind": it.get("kind", "project"),
                                "title": str(it["title"]).strip(),
                                "url": str(it.get("url") or json_url),
                            }
                        )
                stats.fetched += len(items)
            except Exception as exc:
                stats.warnings.append(f"Personal JSON error ({m['slug']}): {exc}")
            continue

        # 2. RSS / Atom feed
        if rss_url:
            try:
                _, xml_text = http_get_text(rss_url, timeout=10, retries=0)
                root = ET.fromstring(xml_text)
                for item in root.findall(".//item")[:10]:
                    t = (item.findtext("title") or "").strip()
                    l = (item.findtext("link") or rss_url).strip()
                    if t:
                        discoveries.append(
                            {"memberSlug": m["slug"], "sourceUrl": rss_url, "kind": "rss", "title": t, "url": l}
                        )
                        stats.fetched += 1
            except Exception as exc:
                stats.warnings.append(f"Personal RSS error ({m['slug']}): {exc}")
            continue

        # 3. Lightweight HTML check (only if explicitly enabled via personal_site_config.check_html)
        if page_url and cfg.get("check_html"):
            try:
                _, html = http_get_text(page_url, timeout=8, retries=0)
                parser = LightweightLinkParser()
                parser.feed(html)
                for text, href in parser.links:
                    if len(text) >= 18 and any(k in text.lower() for k in keywords):
                        discoveries.append(
                            {
                                "memberSlug": m["slug"],
                                "sourceUrl": page_url,
                                "kind": "webpage_candidate",
                                "title": text[:160],
                                "url": urllib.parse.urljoin(page_url, href),
                            }
                        )
                        stats.fetched += 1
            except Exception as exc:
                stats.warnings.append(f"Personal HTML check skipped ({m['slug']}): {exc}")
                stats.status = "partial"

    return discoveries


# ---------------------------------------------------------------------------
# Deduplication, Enrichment, and Protected Merge
# ---------------------------------------------------------------------------


def merge_and_deduplicate(
    existing_pubs: list[dict[str, Any]],
    harvested_pubs: list[dict[str, Any]],
    members: list[dict[str, Any]],
    overrides_doc: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    overrides = overrides_doc.get("overrides") or {}
    exclude_ids = {normalize_doi(x) or x for x in (overrides_doc.get("exclude_ids") or [])}

    merged: list[dict[str, Any]] = []
    by_doi: dict[str, dict[str, Any]] = {}

    def find_match(candidate: dict[str, Any]) -> dict[str, Any] | None:
        doi = normalize_doi(candidate.get("doi"))
        if doi and doi in by_doi:
            return by_doi[doi]
        for item in merged:
            if titles_fuzzy_match(candidate["title"], candidate["year"], item["title"], item["year"]):
                return item
        return None

    def normalize_record(rec: dict[str, Any]) -> dict[str, Any]:
        doi = normalize_doi(rec.get("doi"))
        title = re.sub(r"\s+", " ", (rec.get("title") or "").strip()).rstrip(".")
        venue = (rec.get("venue") or "").strip()
        authors = [a.strip() for a in (rec.get("authors") or []) if a and a.strip()]
        slugs = match_member_slugs(authors, members, rec.get("memberSlugs"))
        out = {
            "id": rec.get("id") or make_publication_id(title, int(rec["year"]), doi),
            "title": title,
            "authors": authors,
            "memberSlugs": slugs,
            "year": int(rec["year"]),
            "venue": venue,
            "type": rec.get("type") or "journal",
            "doi": doi,
            "url": rec.get("url") or (f"https://doi.org/{doi}" if doi else ""),
            "pdfUrl": rec.get("pdfUrl") or "",
            "openAccess": bool(rec.get("openAccess", False)),
            "topics": list(rec.get("topics") or classify_topics(title, venue)),
            "projectIds": list(rec.get("projectIds") or []),
            "featured": bool(rec.get("featured", False)),
            "volume": str(rec.get("volume") or ""),
            "issue": str(rec.get("issue") or ""),
            "pages": str(rec.get("pages") or ""),
            "source": rec.get("source") or "manual",
        }
        if isinstance(rec.get("citations"), int):
            out["citations"] = rec["citations"]
        return out

    # Seed with existing publications first so IDs & manual edits stay untouched
    for raw in existing_pubs:
        rec = normalize_record(raw)
        if rec["doi"] in exclude_ids or rec["id"] in exclude_ids:
            continue
        merged.append(rec)
        if rec["doi"]:
            by_doi[rec["doi"]] = rec

    added: list[dict[str, Any]] = []
    updated_count = 0

    for raw in harvested_pubs:
        cand = normalize_record(raw)
        if cand["doi"] in exclude_ids or cand["id"] in exclude_ids:
            continue

        existing = find_match(cand)
        if existing is not None:
            changed = False
            # Merge lab co-authors without duplicates
            for slug in cand["memberSlugs"]:
                if slug not in existing["memberSlugs"]:
                    existing["memberSlugs"].append(slug)
                    changed = True
            # Fill missing metadata only (never clobber manual edits)
            if not existing["doi"] and cand["doi"]:
                existing["doi"] = cand["doi"]
                existing["url"] = f"https://doi.org/{cand['doi']}"
                by_doi[cand["doi"]] = existing
                changed = True
            if not existing["venue"] and cand["venue"]:
                existing["venue"] = cand["venue"]
                changed = True
            if len(cand["authors"]) > len(existing["authors"]):
                existing["authors"] = cand["authors"]
                existing["memberSlugs"] = match_member_slugs(existing["authors"], members, existing["memberSlugs"])
                changed = True
            for field_name in ("volume", "issue", "pages", "url"):
                if not existing.get(field_name) and cand.get(field_name):
                    existing[field_name] = cand[field_name]
                    changed = True
            if not existing.get("pdfUrl") and cand.get("pdfUrl"):
                existing["pdfUrl"] = cand["pdfUrl"]
                changed = True
            if cand["openAccess"] and not existing["openAccess"]:
                existing["openAccess"] = True
                changed = True
            if isinstance(cand.get("citations"), int) and cand["citations"] > (existing.get("citations") or -1):
                existing["citations"] = cand["citations"]
                changed = True
            if changed:
                updated_count += 1
        else:
            # Ensure unique ID
            existing_ids = {p["id"] for p in merged}
            if cand["id"] in existing_ids:
                cand["id"] = f"{cand['id']}-{len(merged) + 1}"
            merged.append(cand)
            if cand["doi"]:
                by_doi[cand["doi"]] = cand
            added.append(cand)

    # Apply explicit manual_overrides.json (always wins!)
    for p in merged:
        ov = overrides.get(p["doi"]) or overrides.get(p["id"])
        if isinstance(ov, dict):
            for k, v in ov.items():
                p[k] = v

    merged.sort(key=lambda x: (-x["year"], x["title"].lower()))

    diff_stats = {
        "previous_total": len(existing_pubs),
        "new_total": len(merged),
        "added": added,
        "updated_count": updated_count,
    }
    return merged, diff_stats


def enrich_missing_authors_via_crossref(
    pubs: list[dict[str, Any]],
    members: list[dict[str, Any]],
    max_lookups: int = 20,
) -> int:
    enriched = 0
    for p in pubs:
        if enriched >= max_lookups:
            break
        if len(p.get("authors") or []) <= 1 and p.get("doi"):
            try:
                url = f"https://api.crossref.org/works/{urllib.parse.quote(p['doi'])}?mailto={urllib.parse.quote(CONTACT_EMAIL)}"
                item = (http_get_json(url, timeout=12).get("message") or {})
                a_names = [
                    f"{a.get('given', '')} {a.get('family', '')}".strip()
                    for a in (item.get("author") or [])
                    if a.get("family")
                ]
                if a_names:
                    p["authors"] = a_names
                    p["memberSlugs"] = match_member_slugs(a_names, members, p.get("memberSlugs"))
                if not p.get("venue") and item.get("container-title"):
                    p["venue"] = item["container-title"][0]
                if not p.get("volume") and item.get("volume"):
                    p["volume"] = str(item["volume"])
                if not p.get("issue") and item.get("issue"):
                    p["issue"] = str(item["issue"])
                if not p.get("pages") and item.get("page"):
                    p["pages"] = str(item["page"])
                if isinstance(item.get("is-referenced-by-count"), int):
                    p["citations"] = item["is-referenced-by-count"]
                enriched += 1
            except Exception:
                continue
    return enriched


# ---------------------------------------------------------------------------
# PR Summary Markdown Builder
# ---------------------------------------------------------------------------


def build_summary_markdown(
    diff: dict[str, Any],
    source_stats: list[SourceStats],
    discoveries: list[dict[str, Any]],
    dry_run: bool,
) -> str:
    added = diff["added"]
    by_type: dict[str, int] = {}
    for p in added:
        by_type[p["type"]] = by_type.get(p["type"], 0) + 1

    headline_parts = []
    if by_type.get("journal"):
        headline_parts.append(f"+{by_type['journal']} journal papers")
    if by_type.get("conference"):
        headline_parts.append(f"+{by_type['conference']} conference papers")
    if by_type.get("book"):
        headline_parts.append(f"+{by_type['book']} book chapters")
    if by_type.get("report"):
        headline_parts.append(f"+{by_type['report']} reports/datasets")
    if diff["updated_count"]:
        headline_parts.append(f"{diff['updated_count']} metadata updates")
    if discoveries:
        headline_parts.append(f"{len(discoveries)} personal-site items checked")

    headline = ", ".join(headline_parts) if headline_parts else "No new publications found"
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    mode_tag = "DRY-RUN" if dry_run else "WRITE"

    lines = [
        f"## HydroLab Weekly Publication Sync ({mode_tag})",
        "",
        f"**Summary:** {headline}",
        f"**Run timestamp:** `{now_str}`",
        f"**Total publications:** `{diff['previous_total']}` → `{diff['new_total']}`",
        "",
        "### Source Health",
        "| Source | Status | Records Fetched |",
        "|---|---|---:|",
    ]
    for st in source_stats:
        lines.append(f"| {st.name} | `{st.status}` | {st.fetched} |")

    if added:
        lines.extend(["", "### Newly Discovered Publications"])
        for p in added[:25]:
            doi_md = f" ([DOI](https://doi.org/{p['doi']}))" if p.get("doi") else ""
            lines.append(f"- **({p['year']}, {p['type']})** {p['title']} — *{p.get('venue') or 'n/a'}*{doi_md}")
        if len(added) > 25:
            lines.append(f"- *…and {len(added) - 25} more entries*")

    if discoveries:
        lines.extend(["", "### Personal Website Candidate Updates"])
        for d in discoveries[:15]:
            lines.append(f"- `[{d['memberSlug']}]` ({d['kind']}): [{d['title']}]({d['url']})")

    warnings = [w for st in source_stats for w in st.warnings]
    if warnings:
        lines.extend(["", "### Non-Fatal Warnings"])
        for w in warnings[:10]:
            lines.append(f"- {w}")

    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Main CLI Entrypoint
# ---------------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(description="HydroLab weekly multi-source publication harvester")
    parser.add_argument("--dry-run", action="store_true", help="Run full harvest & merge without writing files")
    parser.add_argument("--write", action="store_true", help="Write updated data/publications.json")
    parser.add_argument("--include-scholar", action="store_true", help="Enable optional Google Scholar fallback")
    parser.add_argument("--max-crossref-enrich", type=int, default=15, help="Max Crossref DOI enrichments per run")
    parser.add_argument("--summary-file", type=str, default="", help="Optional path to write Markdown PR summary")
    args = parser.parse_args()

    dry_run = args.dry_run or not args.write
    include_scholar = args.include_scholar or os.environ.get("ENABLE_GOOGLE_SCHOLAR", "").lower() == "true"

    members_doc = json.loads(MEMBERS_FILE.read_text(encoding="utf-8"))
    members = [m for m in members_doc.get("members", []) if m.get("active", True)]
    existing_pubs = json.loads(PUBS_FILE.read_text(encoding="utf-8")) if PUBS_FILE.exists() else []
    overrides_doc = json.loads(OVERRIDES_FILE.read_text(encoding="utf-8")) if OVERRIDES_FILE.exists() else {}

    logger.info("Loaded %d active members and %d existing publications.", len(members), len(existing_pubs))

    st_openalex = SourceStats("OpenAlex API")
    st_orcid = SourceStats("ORCID Public API")
    st_crossref = SourceStats("Crossref Polite Pool")
    st_scopus = SourceStats("Scopus API")
    st_scholar = SourceStats("Google Scholar Fallback")
    st_sites = SourceStats("Personal Websites / Feeds")

    harvested: list[dict[str, Any]] = []
    harvested.extend(harvest_openalex(members, st_openalex))
    harvested.extend(harvest_orcid(members, st_orcid))

    covered_slugs = {slug for p in harvested for slug in p.get("memberSlugs", [])}
    harvested.extend(harvest_crossref_fallback(members, covered_slugs, st_crossref))
    harvested.extend(harvest_scopus(members, st_scopus))
    harvested.extend(harvest_google_scholar(members, include_scholar, st_scholar))

    discoveries = check_personal_websites(members, st_sites)

    merged, diff = merge_and_deduplicate(existing_pubs, harvested, members, overrides_doc)
    enriched_n = enrich_missing_authors_via_crossref(
        diff["added"] if diff["added"] else merged,
        members,
        max_lookups=args.max_crossref_enrich,
    )
    if enriched_n:
        logger.info("Enriched %d publications with full author/citation metadata via Crossref.", enriched_n)

    summary_md = build_summary_markdown(
        diff,
        [st_openalex, st_orcid, st_crossref, st_scopus, st_scholar, st_sites],
        discoveries,
        dry_run=dry_run,
    )

    if args.summary_file:
        Path(args.summary_file).write_text(summary_md, encoding="utf-8")
        logger.info("Wrote summary report to %s", args.summary_file)

    if not dry_run:
        PUBS_FILE.write_text(json.dumps(merged, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        logger.info("Updated %s (%d total publications).", PUBS_FILE, len(merged))
        if discoveries:
            DISCOVERED_FILE.write_text(
                json.dumps(
                    {
                        "updated_at": datetime.now(timezone.utc).isoformat(),
                        "candidates": discoveries,
                    },
                    indent=2,
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )
    else:
        logger.info("DRY-RUN complete. No files were modified.")

    print("\n" + summary_md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
