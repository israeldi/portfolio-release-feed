"""Read the public itch.io offer before announcing it in the product feed."""
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
import json
from pathlib import Path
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


def has_recent_observation(now, active):
    try:
        proof = json.loads(Path(__file__).with_name("reconcile-sale-observation.json").read_text())
        checked = datetime.fromisoformat(proof["observed_at_utc"])
        return (
            proof["sale_url"] == SALE_PAGE and proof["product_url"] == PRODUCT_PAGE and proof["trial_url"] == TRIAL_PAGE
            and proof["start"] == START.isoformat() and proof["end"] == END.isoformat() and proof["minimum_usd_cents"] == 720
            and checked.tzinfo is not None and ANNOUNCED <= checked <= now and now - checked <= timedelta(hours=36)
            and (START <= checked < END) == active and proof["state"] == ("active" if active else "scheduled")
        )
    except (OSError, TypeError, ValueError, KeyError):
        return False


def storefront_matches(raw, active):
    page = SaleLinks()
    page.feed(raw)
    if len(page.widgets) != 1:
        return None
    widget = re.escape(next(iter(page.widgets)))
    match = re.search(r"""init_Sale\(\s*['"]#""" + widget + r"""['"]\s*,\s*(\{[^{}]+\})\s*\)""", raw)
    if not match:
        return None
    native = json.loads(match[1])
    return (
        native.get("id") == 236361 and native.get("can_be_bought") is active
        and native.get("start_date") == "2026-12-17T18:00:00Z" and native.get("end_date") == "2027-01-05T18:00:00Z"
        and page.projects == {("game:5530024:title", PRODUCT_PAGE)} and page.trial_visible
        and len(page.prices) == 1 and bool(re.search(r"\$7\.20(?!\d)", next(iter(page.prices))))
    )


def offer_notice(now, read=read_sale, retained=has_recent_observation):
    if not ANNOUNCED <= now < END:
        return None
    active = now >= START
    try:
        matches = storefront_matches(read(), active)
    except (OSError, ValueError) as error:
        print(f"Reconcile storefront read unavailable: {type(error).__name__}")
        matches = None
    if matches is False:
        print("Reconcile storefront details differ from the approved offer")
        return None
    if matches is None:
        if not retained(now, active):
            return None
        print("Reconcile offer uses a recent, same-phase storefront observation")
    title = "Reconcile Winter Sale on itch.io" if active else "Reconcile Winter Sale starts December 17"
    text = ("Itch.io lists a US$7.20 minimum for Reconcile CSV Review during the Winter Sale, December 17, 2026 at 1 p.m. "
            "through January 5, 2027 at 1 p.m. Eastern. Try the free spreadsheet example before you decide.")
    return title, text, START if active else ANNOUNCED
