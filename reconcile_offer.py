"""Read the public itch.io offer before announcing it in the product feed."""
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
import re
from urllib.parse import urljoin
from urllib.request import HTTPRedirectHandler, Request, build_opener

SALE_PAGE = "https://itch.io/s/236361/reconcile-winter-sale-20-off"
PRODUCT_PAGE = "https://idiego612.itch.io/reconcile-csv-review"
TRIAL_PAGE = "https://reconcile-spreadsheet-review.idiego612.chatgpt.site/review/"
ANNOUNCED = datetime(2026, 12, 15, 7, tzinfo=timezone.utc)
START = datetime.fromisoformat("2026-12-17T18:00:00Z")
END = datetime.fromisoformat("2027-01-05T18:00:00Z")
MAX_DOCUMENT = 150_000


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class SaleLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.widgets = set()
        self.projects = set()
        self.prices = set()
        self.trial_visible = False

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        classes = set((fields.get("class") or "").split())
        identifier = fields.get("id") or ""
        if tag == "div" and "sale_page" in classes and re.fullmatch(r"sale_\d+", identifier):
            self.widgets.add(identifier)
        if tag != "a":
            return
        href = urljoin(SALE_PAGE, fields.get("href") or "")
        label = fields.get("data-label") or ""
        if re.fullmatch(r"game:\d+:title", label):
            self.projects.add((label, href))
        if href == SALE_PAGE and {"price_tag", "sale"} <= classes:
            self.prices.add(fields.get("title") or "")
        if href == TRIAL_PAGE:
            self.trial_visible = True


def read_sale():
    request = Request(SALE_PAGE, headers={"User-Agent": "IsraelDiegoPortfolioFeed/1.0"})
    with build_opener(NoRedirect()).open(request, timeout=8) as response:
        data = response.read(MAX_DOCUMENT + 1)
    if len(data) > MAX_DOCUMENT:
        raise ValueError("Offer page exceeded read limit")
    return data.decode("utf-8")


def offer_notice(now, read=read_sale):
    if not ANNOUNCED <= now < END:
        return None
    active = now >= START
    try:
        raw = read()
        page = SaleLinks()
        page.feed(raw)
        if len(page.widgets) != 1:
            return None
        widget = re.escape(next(iter(page.widgets)))
        match = re.search(r"""init_Sale\(\s*['"]#""" + widget + r"""['"]\s*,\s*(\{[^{}]+\})\s*\)""", raw)
        if not match:
            return None
        native = json.loads(match[1])
        if native.get("id") != 236361 or native.get("can_be_bought") is not active:
            return None
        if native.get("start_date") != "2026-12-17T18:00:00Z" or native.get("end_date") != "2027-01-05T18:00:00Z":
            return None
        if page.projects != {("game:5530024:title", PRODUCT_PAGE)} or not page.trial_visible:
            return None
        if len(page.prices) != 1 or not re.search(r"\$7\.20(?!\d)", next(iter(page.prices))):
            return None
    except (OSError, ValueError):
        return None
    title = "Reconcile Winter Sale on itch.io" if active else "Reconcile Winter Sale starts December 17"
    text = ("Itch.io lists a US$7.20 minimum for Reconcile CSV Review during the Winter Sale, December 17, 2026 at 1 p.m. "
            "through January 5, 2027 at 1 p.m. Eastern. Try the free spreadsheet example before you decide.")
    return title, text, START if active else ANNOUNCED
