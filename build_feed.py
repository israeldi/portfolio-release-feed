"""Publish a subscriber feed from Israel Diego's existing public feeds."""
from dataclasses import dataclass
from datetime import datetime, timezone
from html import escape
from pathlib import Path
import re
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

PORTFOLIO = "https://israeldi.github.io"
BASE = PORTFOLIO + "/portfolio-release-feed/"
ATOM = "http://www.w3.org/2005/Atom"
YOUTUBE = "http://www.youtube.com/xml/schemas/2015"
CHANNEL = "UCNtOMGF2JZCi3nDs-1kBV2A"
CHANNEL_URL = "https://www.youtube.com/channel/" + CHANNEL
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}\Z")
MAX_RESPONSE = 2 * 1024 * 1024
TITLE = "Updates from Israel Diego"
DESCRIPTION = "New resources, product releases and Echoes of Eden videos."


@dataclass(frozen=True)
class Source:
    name: str
    url: str
    identity: str
    release_root: str = ""


def github_source(name, repository, repository_id):
    root = f"https://github.com/israeldi/{repository}/releases"
    return Source(name, root + ".atom", f"tag:github.com,2008:Repository/{repository_id}/", root)


SOURCES = (
    Source("Portfolio", PORTFOLIO + "/updates.xml", PORTFOLIO + "/updates.xml"),
    Source("Echoes of Eden", "https://www.youtube.com/feeds/videos.xml?channel_id=" + CHANNEL,
           CHANNEL_URL),
    github_source("Reconcile", "reconcile-csv-review-trial", "1485894273"),
    github_source("Flamingo tools", "flamingo-api-examples", "1441138352"),
)


@dataclass(frozen=True)
class Entry:
    source: Source
    identifier: str
    url: str
    title: str
    updated: datetime
    published: datetime
    summary: str


def atom(name):
    return f"{{{ATOM}}}{name}"


def bounded_text(node, name, maximum):
    return " ".join(node.findtext(atom(name), "").split())[:maximum]


def timestamp(value):
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("Feed dates must specify a time zone")
    return result.astimezone(timezone.utc)


def fetch(source):
    request = Request(source.url, headers={"User-Agent": "IsraelDiegoPortfolioFeed/1.0"})
    with urlopen(request, timeout=15) as response:
        if response.status != 200 or response.url != source.url:
            raise ValueError("Unexpected feed destination or HTTP status")
        if response.headers.get_content_type() not in {"application/atom+xml", "application/xml", "text/xml"}:
            raise ValueError("Unexpected feed media type")
        document = response.read(MAX_RESPONSE + 1)
    if len(document) > MAX_RESPONSE or re.search(br"<!\s*(DOCTYPE|ENTITY)\b", document, re.IGNORECASE):
        raise ValueError("Feed exceeded its size limit or contained an XML declaration for entities")
    return document


def link_for(entry):
    for link in entry.findall(atom("link")):
        if link.get("rel", "alternate") == "alternate":
            return link.get("href", "")
    return ""


def valid_entry(source, entry, identifier, url):
    address = urlsplit(url)
    if address.scheme != "https" or address.username or address.password or address.fragment:
        return False
    if source.release_root:
        if not url.startswith(source.release_root + "/tag/") or address.query:
            return False
        tag = url.removeprefix(source.release_root + "/tag/")
        return bool(tag) and identifier == source.identity + tag
    if source.identity == CHANNEL_URL:
        video = entry.findtext(f"{{{YOUTUBE}}}videoId", "")
        return (bool(VIDEO_ID.fullmatch(video))
                and entry.findtext(f"{{{YOUTUBE}}}channelId") == CHANNEL
                and identifier == f"yt:video:{video}"
                and url in (f"https://www.youtube.com/watch?v={video}",
                            f"https://www.youtube.com/shorts/{video}"))
    return (address.netloc == "israeldi.github.io" and address.path.startswith("/")
            and not address.path.startswith("//") and not address.query and identifier == url)


def parse(source, document):
    feed = ET.fromstring(document)
    if feed.tag != atom("feed"):
        raise ValueError("Expected an Atom feed")
    identity = feed.findtext(atom("id"))
    if source.release_root:
        valid_identity = identity == "tag:github.com,2008:" + source.release_root
    elif source.identity == CHANNEL_URL:
        valid_identity = feed.findtext(f"{atom('author')}/{atom('uri')}") == CHANNEL_URL
    else:
        valid_identity = identity == source.identity
    if not valid_identity:
        raise ValueError("Source feed identity did not match")

    entries = []
    seen = set()
    for node in feed.findall(atom("entry")):
        identifier, url = node.findtext(atom("id"), ""), link_for(node)
        title = bounded_text(node, "title", 240)
        if not title or not valid_entry(source, node, identifier, url) or identifier in seen:
            raise ValueError("Invalid or duplicate entry in the source feed")
        seen.add(identifier)
        if source.identity == CHANNEL_URL:
            short = url.startswith("https://www.youtube.com/shorts/")
            title = re.split(r"\s+\|\s+|\s+#shorts\b", title, maxsplit=1, flags=re.IGNORECASE)[0]
            if short:
                title += " (Short)"
        updated = timestamp(node.findtext(atom("updated"), ""))
        original = node.findtext(atom("published"))
        published = timestamp(original) if original else updated
        summary = bounded_text(node, "summary", 380) if source.identity == PORTFOLIO + "/updates.xml" else ""
        entries.append(Entry(source, identifier, url, title, updated, published, summary))
    if not entries:
        raise ValueError("The source feed returned no entries")
    return entries


def atom_document(entries):
    ET.register_namespace("", ATOM)
    feed = ET.Element(atom("feed"))
    ET.SubElement(feed, atom("title")).text = TITLE
    ET.SubElement(feed, atom("subtitle")).text = DESCRIPTION
    ET.SubElement(feed, atom("id")).text = BASE + "feed.xml"
    ET.SubElement(feed, atom("updated")).text = max(item.updated for item in entries).isoformat()
    author = ET.SubElement(feed, atom("author"))
    ET.SubElement(author, atom("name")).text = "Israel Diego"
    ET.SubElement(feed, atom("link"), rel="self", href=BASE + "feed.xml", type="application/atom+xml")
    ET.SubElement(feed, atom("link"), rel="alternate", href=BASE, type="text/html")
    for item in entries:
        entry = ET.SubElement(feed, atom("entry"))
        ET.SubElement(entry, atom("id")).text = item.identifier
        ET.SubElement(entry, atom("title")).text = item.title
        ET.SubElement(entry, atom("published")).text = item.published.isoformat()
        ET.SubElement(entry, atom("updated")).text = item.updated.isoformat()
        ET.SubElement(entry, atom("link"), rel="alternate", href=item.url, type="text/html")
        ET.SubElement(entry, atom("category"), term=item.source.name)
        if item.summary:
            ET.SubElement(entry, atom("summary"), type="text").text = item.summary
    ET.indent(feed)
    return ET.tostring(feed, encoding="utf-8", xml_declaration=True)


def html_document(entries):
    groups = []
    for source in SOURCES:
        rows = []
        for item in (item for item in entries if item.source == source):
            day = item.published.date()
            summary = f"<p>{escape(item.summary)}</p>" if item.summary else ""
            rows.append(f'<li><time datetime="{day}">{day:%b %d, %Y}</time> '
                        f'<a href="{escape(item.url)}">{escape(item.title)}</a>{summary}</li>')
        groups.append(f"<section><h2>{escape(source.name)}</h2><ul>{''.join(rows)}</ul></section>")
    return f"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{TITLE}</title>
<meta name="description" content="{DESCRIPTION}">
<link rel="canonical" href="{BASE}">
<link rel="alternate" href="{BASE}feed.xml" type="application/atom+xml" title="{TITLE}">
<style>
:root {{ color-scheme: light dark; font: 100%/1.55 system-ui, sans-serif; }}
body {{ margin: 0; }}
main {{ max-width: 62rem; padding: 2rem clamp(1rem,4vw,3rem); margin: auto; }}
h1 {{ font: 700 clamp(2rem,5vw,3.2rem)/1.15 Georgia, serif; margin: 1.4rem 0 .4rem; }}
h2 {{ font: 700 1.45rem Georgia, serif; }}
nav {{ display: flex; flex-wrap: wrap; gap: .5rem 1.3rem; }}
section {{ border-top: 1px solid currentColor; margin: 1.8rem 0; }}
ul {{ padding-left: 1.2rem; }}
li {{ margin: .55rem 0; }}
li p {{ margin: .15rem 0 .75rem; }}
time {{ font-variant-numeric: tabular-nums; font-size: .85rem; margin-right: .6rem; }}
a {{ text-underline-offset: .15em; }}
</style>
<main>
<nav aria-label="Source sites">
<a href="{PORTFOLIO}/products/">Products and free resources</a>
<a href="{PORTFOLIO}/echoes-of-eden/">Echoes of Eden</a>
</nav>
<h1>{TITLE}</h1>
<p>{DESCRIPTION}</p>
<p><a href="feed.xml">Subscribe in a feed reader</a></p>
{''.join(groups)}
</main>
</html>
"""


def main():
    entries = {}
    for source in SOURCES:
        try:
            for item in parse(source, fetch(source)):
                earlier = entries.get(item.identifier)
                if earlier and earlier.url != item.url:
                    raise ValueError("Conflicting stable item identity")
                if not earlier or item.updated > earlier.updated:
                    entries[item.identifier] = item
        except (OSError, ValueError, ET.ParseError) as error:
            raise SystemExit(f"{source.name}: {error}") from error
    ordered = sorted(entries.values(), key=lambda item: (item.published, item.identifier), reverse=True)
    output = Path("_site")
    output.mkdir(exist_ok=True)
    (output / "feed.xml").write_bytes(atom_document(ordered))
    (output / "index.html").write_text(html_document(ordered), encoding="utf-8")
    for source in SOURCES:
        print(f"{source.name}: {sum(item.source == source for item in ordered)} entries")


if __name__ == "__main__":
    main()
