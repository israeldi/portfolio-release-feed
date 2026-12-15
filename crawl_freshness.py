"""Preserve date-only sitemap metadata for meaningful changes to collection pages."""

from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.request import HTTPRedirectHandler, Request, build_opener


STATE_FILE = "crawl-freshness.json"
BASELINE_FILE = Path(__file__).with_name("crawl-freshness-baseline.json")
MAIN = re.compile(r"<main>(.*?)</main>", re.DOTALL)
STATUS = re.compile(r'<p\b[^>]*\brole="status"[^>]*>.*?</p>', re.DOTALL)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def content_digest(html):
    """Fingerprint the generated main text, entry links, and collection navigation."""
    [main] = MAIN.findall(html)
    significant = " ".join(STATUS.sub("", main).split())
    return sha256(significant.encode("utf-8")).hexdigest()


def valid_records(document, today):
    if document.get("schema") != 1 or not isinstance(document.get("pages"), dict):
        raise ValueError("Invalid crawl freshness data")
    records = {}
    for url, record in document["pages"].items():
        if not isinstance(record, dict) or not re.fullmatch(r"[0-9a-f]{64}", str(record.get("digest", ""))):
            continue
        lastmod = record.get("lastmod")
        if lastmod is not None:
            if not isinstance(lastmod, str):
                continue
            try:
                parsed = date.fromisoformat(lastmod)
            except ValueError:
                continue
            if parsed.isoformat() != lastmod or parsed > today:
                continue
        records[url] = {"digest": record["digest"], "lastmod": lastmod}
    return records


def previous_records(base, today):
    """Use the published state. A temporary read failure cannot create new dates."""
    url = base + STATE_FILE
    request = Request(url, headers={"User-Agent": "IsraelDiegoPortfolioFeed/1.0", "Cache-Control": "no-cache"})
    try:
        with build_opener(NoRedirect()).open(request, timeout=8) as response:
            body = response.read(16_385)
            if (response.status != 200 or response.url != url
                    or response.headers.get_content_type() != "application/json" or len(body) > 16_384):
                raise ValueError("Unexpected crawl freshness response")
        return valid_records(json.loads(body), today), True
    except (OSError, ValueError, AttributeError):
        pass
    baseline = valid_records(json.loads(BASELINE_FILE.read_text()), today)
    return baseline, False


def update_records(pages, old, today, allow_changed_dates):
    records = {}
    for url, html in pages.items():
        digest = content_digest(html)
        previous = old.get(url)
        lastmod = None
        if previous:
            if digest == previous["digest"]:
                lastmod = previous["lastmod"]
            elif allow_changed_dates:
                lastmod = today.isoformat()
        records[url] = {"digest": digest, "lastmod": lastmod}
    return records
