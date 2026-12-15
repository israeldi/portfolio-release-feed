"""Publish a subscriber feed from Israel Diego's existing public feeds."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime, parsedate_to_datetime
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from time import sleep
from urllib.error import HTTPError
from urllib.parse import unquote, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen
from xml.etree import ElementTree as ET

from crawl_freshness import STATE_FILE, previous_records, update_records
from offers_calendar import calendar_document
from reconcile_offer import ANNOUNCED, SALE_PAGE, TRIAL_PAGE, offer_notice

PORTFOLIO = "https://israeldi.github.io"
MONTHSTACK_HOST = "monthstack-product-demo.idiego612.chatgpt.site"
MONTHSTACK_UPDATES = f"https://{MONTHSTACK_HOST}/updates.xml"
MONTHSTACK_ENTRY_PREFIX = f"tag:{MONTHSTACK_HOST},"
BOOK_ROOT = PORTFOLIO + "/the-book-of-fullness/"
BOOK_NAME = "The Book of Fullness"
BOOK_SAMPLE = "https://read.amazon.com/sample/B0HRT6BVFR"
BOOK_EDITION = "https://www.amazon.com/dp/B0HRT6BVFR"
BOOK_PAPERBACK = "https://www.amazon.com/dp/B0HVHM154N"
BOOK_AUTHOR_CREDIT = "the book of fullness by israel diego"
BOOK_OWNED_ROUTE = re.compile(re.escape(BOOK_ROOT) + r"[a-z0-9]+(?:-[a-z0-9]+)*/")
SPANISH_READING_PLAN = BOOK_ROOT + "eclesiastes-en-siete-dias/"
SPANISH_BOOK_SITE = "https://the-book-of-fullness-global.idiego612.chatgpt.site/"
BOOK_GROUP_GUIDE = SPANISH_BOOK_SITE + "guides/en/"
BOOK_READING_GUIDES = (
    (BOOK_GROUP_GUIDE, "Open the free 30-minute Ecclesiastes reading-group guide"),
    (SPANISH_READING_PLAN, "Sigue el plan gratuito Siete días con Eclesiastés"),
)
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
BASE = PORTFOLIO + "/portfolio-release-feed/"
R_TUTORIALS_FEED_URL = PORTFOLIO + "/r-tutorials/feed.xml"
OFFERS_CALENDAR = "offers.ics"
ATOM = "http://www.w3.org/2005/Atom"
YOUTUBE = "http://www.youtube.com/xml/schemas/2015"
MEDIA = "http://search.yahoo.com/mrss/"
OBSERVATIONS = "https://israeldi.github.io/portfolio-release-feed/public-observations/1"
CHANNEL = "UCNtOMGF2JZCi3nDs-1kBV2A"
CHANNEL_URL = "https://www.youtube.com/channel/" + CHANNEL
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}\Z")
YOUTUBE_EMBED = re.compile(r"https://www\.youtube(?:-nocookie)?\.com/embed/([A-Za-z0-9_-]{11})(?:\?[^#]*)?")
ECHOES_ROOT = PORTFOLIO + "/echoes-of-eden/"
ECHOES_YEAR_END_GUIDE = ECHOES_ROOT + "before-the-year-turns/"
ECHOES_GUIDE_URL = re.compile(re.escape(ECHOES_ROOT) + r"[a-z0-9-]+/\Z")
ECHOES_GUIDE_LABEL = "Read the companion guide"
PRODUCT_VIDEO_START = datetime(2026, 12, 15, 9, 35, tzinfo=timezone.utc)
NIB_ID = 6829138641
NIB_NAME = "Nib’s Little Kitchen"
NIB_SUPPORT = PORTFOLIO + "/nibs-little-kitchen-support/"
NIB_ORDERS_ACTIVITY = NIB_SUPPORT + "activities/pretend-orders/"
NIB_PRINTABLE_MENU = NIB_SUPPORT + "printable-menu.html"
NIB_PHONE_PREVIEW = NIB_SUPPORT + "phone-preview.html"
NIB_PHONE_PREVIEW_LABEL = "Watch the phone-size gameplay preview"
SITEMAP = "http://www.sitemaps.org/schemas/sitemap/0.9"
VIDEO = "http://www.google.com/schemas/sitemap-video/1.1"
MAX_RESPONSE = 2 * 1024 * 1024
MAX_WALKTHROUGH_HTML = 300_000
TITLE = "Updates from Israel Diego"
DESCRIPTION = "New resources, product releases and Echoes of Eden videos."
SHARE_IMAGE = PORTFOLIO + "/assets/images/profile_pic.png"
PRODUCT_REFERRALS = {
    "Monthstack": (
        "https://diego612.gumroad.com/l/ljztne",
        "Explore Monthstack’s Etsy bookkeeping templates",
    ),
    "Reconcile": (
        PORTFOLIO + "/reconcile-csv-review-trial/",
        "Try Reconcile with fictional invoice and payment records",
    ),
    "Flamingo tools": (
        PORTFOLIO + "/flamingo-api-operations/",
        "Explore Flamingo API operations, contracts, and output checks",
    ),
    "Flamingo File Tools MCP": (
        PORTFOLIO + "/flamingo-file-tools/",
        "Verify the Flamingo File Tools bundle and choose an API",
    ),
    "CreativePack": (
        PORTFOLIO + "/products/creativepack-zip-preflight/",
        "Watch the free CreativePack ZIP-budget preflight",
    ),
    "Report Evidence Graph": (
        PORTFOLIO + "/report-evidence-graph-relate/",
        "Trace a fictional report claim to its source evidence",
    ),
    "Web Kit": (
        "https://github.com/israeldi/Web_Kit/blob/master/.github/first-publish-checklist.md",
        "Use the free GitHub Pages first-publish checklist",
    ),
    NIB_NAME: (
        NIB_SUPPORT + "press.html",
        "Open the Nib’s Little Kitchen press kit and gameplay footage",
    ),
}


# Each destination must still appear on its corresponding public walkthrough.
WALKTHROUGH_ACTIONS = {
    "/products/access-file-extractor-demo/": PORTFOLIO + "/flamingo-api-operations/#access-export",
    "/products/archiveproof-demo/": PORTFOLIO + "/archiveproof/same-page/",
    "/products/calcreceipt-demo/": PORTFOLIO + "/calcreceipt/",
    "/products/chartreceipt-demo/": PORTFOLIO + "/chartreceipt-two-slides-one-workbook/",
    "/products/creativepack-zip-preflight/": PORTFOLIO + "/creativepack/#check-the-byte-budget-before-processing",
    "/products/editionreceipt-demo/": PORTFOLIO + "/editionreceipt/",
    "/products/guidebranch-demo/": PORTFOLIO + "/guidebranch/replay-a-corrected-answer/",
    "/products/localereceipt-demo/": PORTFOLIO + "/localereceipt/",
    "/products/patterncopy-demo/": PORTFOLIO + "/patterncopy/",
    "/products/reconcile-invoice-payment-walkthrough/": "https://reconcile-spreadsheet-review.idiego612.chatgpt.site/walkthrough/",
    "/products/report-evidence-graph-demo/": PORTFOLIO + "/report-evidence-graph-relate/",
    "/products/shelfrelay-onix-demo/": PORTFOLIO + "/shelfrelay-onix/",
    "/products/technical-workflow-motion/": (
        "https://github.com/israeldi/lane-f-technical-vector-example/"
        "blob/bf0ac3d3dab9eacce3948475ecbb3d4e8f8e1653/motion/README.md"
    ),
}


@dataclass(frozen=True)
class Source:
    name: str
    url: str
    identity: str
    release_root: str = ""
    format: str = "atom"
    channel_id: str = ""


def youtube_source(name, channel_id):
    return Source(name, "https://www.youtube.com/feeds/videos.xml?channel_id=" + channel_id,
                  "https://www.youtube.com/channel/" + channel_id, channel_id=channel_id)


def github_source(name, repository, repository_id):
    root = f"https://github.com/israeldi/{repository}/releases"
    releases_api = f"https://api.github.com/repos/israeldi/{repository}/releases?per_page=10"
    return Source(name, releases_api, f"tag:github.com,2008:Repository/{repository_id}/", root, format="github")


RECONCILE = github_source("Reconcile", "reconcile-csv-review-trial", "1485894273")
WEB_KIT = github_source("Web Kit", "Web_Kit", "169651657")
REPORT_EVIDENCE_GRAPH = github_source("Report Evidence Graph", "report-evidence-graph-relate", "1484149237")
DEVELOPER_VIDEOS = youtube_source("Israel Diego on YouTube", "UCF06v0iKMuxwjg2IE6SiNqQ")
RECONCILE_VIDEOS = youtube_source("Reconcile CSV Review on YouTube", "UCJlmEgZ97DD0qKu9ze6CS0w")
PRODUCT_VIDEO_SOURCES = (DEVELOPER_VIDEOS, RECONCILE_VIDEOS)
ECHOES_GUIDE_SITEMAP = Source("Echoes of Eden guides", ECHOES_ROOT + "video-sitemap.xml", ECHOES_ROOT)
BOOK_READINGS = Source("Readings from The Book of Fullness", ECHOES_GUIDE_SITEMAP.url, ECHOES_ROOT)
NIB_ACTIVITIES = Source(
    "Nib’s family activities",
    "https://github.com/israeldi/nibs-little-kitchen-support/commits/main/activities/pretend-orders.atom",
    "tag:github.com,2008:/israeldi/nibs-little-kitchen-support/commits/main/activities/pretend-orders",
)
PRODUCT_VIDEO_ARCHIVE = {
    DEVELOPER_VIDEOS: frozenset({
        "9cIiwEyw29U", "TltfrMKLZdE", "xkY62DZufsA", "LVkE8rdyYDA", "fNOiFI0AqOQ", "2sWUEiwyWHw",
        "QdhIFlu61LE", "8BYAbATHOCc", "zP4Nyem1Ywg", "FAHl9yr5u_o", "d_EdOoZVCAw",
    }),
    RECONCILE_VIDEOS: frozenset({"k-XBRAhdHaY", "ydk6TxwZqQc", "akLxC-i4TdI", "uKzbPlkYGkc", "Mc5rJf0ISZ0", "7ST-l9sNVgA"}),
}
# The three first-party pages also link their companion YouTube clip alongside a self-hosted player.
SELF_HOSTED_VIDEO_COMPANIONS = {
    PORTFOLIO + "/products/archiveproof-demo/": "8BYAbATHOCc",
    PORTFOLIO + "/products/chartreceipt-demo/": "LVkE8rdyYDA",
    PORTFOLIO + "/products/guidebranch-demo/": "xkY62DZufsA",
}
RECONCILE_BROWSER = "https://reconcile-spreadsheet-review.idiego612.chatgpt.site"
RECONCILE_VIDEO_ACTION = (RECONCILE_BROWSER + "/try/", "Try Reconcile in your browser")
PRODUCT_VIDEO_ACTIONS = {
    "9cIiwEyw29U": (PORTFOLIO + "/practice/sql-day-7-retention/", "Run the free SQL cohort exercise"),
    "TltfrMKLZdE": (NIB_PHONE_PREVIEW, "Watch more gameplay and find parent information"),
    "fNOiFI0AqOQ": (PORTFOLIO + "/practice/python-data-science-exercises/", "Try the free Python practice exercises"),
    "akLxC-i4TdI": (RECONCILE_BROWSER + "/walkthrough/", "Work through the fictional spreadsheet example"),
}

QUANT_NOTE_FEED = PORTFOLIO + "/quantlab/feed.xml"
QUANT_NOTES = Source("Quant Lab finance notes", QUANT_NOTE_FEED, QUANT_NOTE_FEED)
QUANT_VOLATILITY_NOTE = PORTFOLIO + "/quantlab/notes/realized-volatility-and-sampling/"
FERMI_FEED_URL = PORTFOLIO + "/quantlab/fermi/feed.xml"
FERMI_EXAMPLES = Source("Fermi worked examples", FERMI_FEED_URL, FERMI_FEED_URL)


PORTFOLIO_UPDATES = Source("Portfolio", PORTFOLIO + "/updates.xml", PORTFOLIO + "/updates.xml")
MONTHSTACK = Source("Monthstack", MONTHSTACK_UPDATES, MONTHSTACK_UPDATES)
R_TUTORIALS = Source("R tutorials", R_TUTORIALS_FEED_URL, PORTFOLIO + "/r-tutorials/", format="rss")
R_TUTORIAL_ROUTE = re.compile(re.escape(R_TUTORIALS.identity) + r"[a-z0-9]+(?:-[a-z0-9]+)*/")

SOURCES = (
    FERMI_EXAMPLES,
    QUANT_NOTES,
    MONTHSTACK,
    PORTFOLIO_UPDATES,
    youtube_source("Echoes of Eden", CHANNEL),
    RECONCILE,
    github_source("Flamingo tools", "flamingo-api-examples", "1441138352"),
    github_source("Flamingo File Tools MCP", "flamingo-file-tools-mcp", "1441389691"),
    github_source("CreativePack", "creativepack-optimize-action", "1441261586"),
    WEB_KIT,
    REPORT_EVIDENCE_GRAPH,
    Source("Product walkthroughs", PORTFOLIO + "/products/video-sitemap.xml",
           PORTFOLIO + "/products/", format="sitemap"),
    R_TUTORIALS,
    Source(NIB_NAME, f"https://itunes.apple.com/lookup?id={NIB_ID}&country=us",
           "com.israeldi.nibslittlekitchen", format="apple"),
    *PRODUCT_VIDEO_SOURCES,
)

LESSONS = Source("Runnable Python and R lessons", "https://gist.github.com/israeldi",
                 "https://gist.github.com/israeldi/")
PRACTICE_LESSONS = Source("SQL and quantitative finance lessons", PORTFOLIO + "/practice/", PORTFOLIO + "/practice/")
SQL_INVOICES = LESSONS.identity + "a8441c10ac200ed29121a7fc43e75310"
SQL_RETENTION = "https://github.com/israeldi/israeldi/blob/main/ds-ml-interview-masterpack-free-preview.md"
SQL_MACHINE_COUNTS = PORTFOLIO + "/practice/sql-count-readings-by-machine/"
R_HELD_OUT_RIGS = LESSONS.identity + "c53def5c3f58ae2c5fcf4e24a0d490a1"
PYTHON_PANDAS_PIVOT = LESSONS.identity + "a4fd5c1052c1b46e00d90e162453819f"
PYTHON_REALIZED_VOLATILITY = LESSONS.identity + "1a57e70e4f755532620b3f61cd9182d5"
PYTHON_CSV_RECORDS = PORTFOLIO + "/practice/python-count-csv-records/"
TIME_SERIES_LABEL_GAP = PORTFOLIO + "/quantlab/label-gap/"
PYTHON_INVOICE_REFERENCES = "https://www.kaggle.com/code/israeldiegoguerra/keep-leading-zeros-in-invoice-references"
MONTE_CARLO_INTERVALS = PORTFOLIO + "/bookdown/lessons/monte-carlo-two-intervals/"
PYTHON_LESSON_IDS = {
    PYTHON_CSV_RECORDS, PYTHON_PANDAS_PIVOT, PYTHON_REALIZED_VOLATILITY,
    PYTHON_INVOICE_REFERENCES, MONTE_CARLO_INTERVALS,
}
MONTE_CARLO = PORTFOLIO + "/projects/monte-carlo-bookdown-guide/"
PORTFOLIO_REBALANCING = PORTFOLIO + "/bookdown/lessons/portfolio-rebalancing/"
PORTFOLIO_REBALANCING_REVISIONS = Source(
    "Portfolio rebalancing worksheet revisions",
    "https://github.com/israeldi/bookdown/commits/master/lessons/portfolio-rebalancing.atom",
    "tag:github.com,2008:/israeldi/bookdown/commits/master/lessons/portfolio-rebalancing",
)
FINANCE_LESSON_IDS = frozenset({MONTE_CARLO, PORTFOLIO_REBALANCING, PYTHON_REALIZED_VOLATILITY, TIME_SERIES_LABEL_GAP})
WEALTH_EXERCISE = "https://github.com/israeldi/israeldi/tree/main/wealth-budget-check"
WEALTH_REVISIONS = Source(
    "Wealth budget exercise revisions",
    "https://github.com/israeldi/israeldi/commits/main/wealth-budget-check.atom",
    "tag:github.com,2008:/israeldi/israeldi/commits/main/wealth-budget-check",
)
QUOTE_CALCULATOR = PORTFOLIO + "/freelance-quote-preview/"
QUOTE_REVISIONS = Source(
    "Freelance quote calculator",
    "https://github.com/israeldi/freelance-quote-preview/commits/main.atom",
    "tag:github.com,2008:/israeldi/freelance-quote-preview/commits/main",
)
R_WORKBOOK = (PORTFOLIO + "/statistical-learning-in-r/", "Explore the companion Statistical Learning in R workbook")
QUANT_FINANCE = (PORTFOLIO + "/quantitative-finance-masterclass/", "Try the browser example and explore the quantitative finance course")
LEARNING_REFERRALS = {
    PYTHON_INVOICE_REFERENCES: (
        "https://github.com/israeldi/reconcile-csv-review-trial/tree/main/examples/reference-leading-zeros",
        "See the fictional CSVs and reproduce the comparison in the free browser trial",
    ),
    TIME_SERIES_LABEL_GAP: (PORTFOLIO + "/projects/pairs-trading-machine-learning/",
                            "See the time-series research project"),
    PYTHON_CSV_RECORDS: (
        PORTFOLIO + "/practice/python-data-science-exercises/",
        "Try the next free Python exercise and see the companion workbook",
    ),
    PYTHON_PANDAS_PIVOT: (
        PORTFOLIO + "/practice/python-data-science-exercises/",
        "Practice more Python exercises and see the companion workbook",
    ),
    R_HELD_OUT_RIGS: R_WORKBOOK,
    PYTHON_REALIZED_VOLATILITY: QUANT_FINANCE,
    SQL_INVOICES: PRODUCT_REFERRALS["Reconcile"],
    SQL_MACHINE_COUNTS: (SQL_MACHINE_COUNTS + "Count-Readings-by-Machine.sql", "Download the SQLite query"),
    SQL_RETENTION: (
        PORTFOLIO + "/data-science-ml-interview-masterpack/",
        "Try the interview exercises and explore the full preparation pack",
    ),
    MONTE_CARLO: QUANT_FINANCE,
    PORTFOLIO_REBALANCING: QUANT_FINANCE,
    QUANT_VOLATILITY_NOTE: QUANT_FINANCE,
    WEALTH_EXERCISE: (
        PORTFOLIO + "/ultimate-wealth-building-blueprint/",
        "Read the companion worked budget and explore the Wealth-Building Blueprint",
    ),
}


@dataclass(frozen=True)
class Subscription:
    path: str
    landing: str
    label: str
    title: str
    description: str
    sources: frozenset[str]
    language: str = "en"


ALL_UPDATES = Subscription(
    "feed.xml", "", "All updates", TITLE, DESCRIPTION,
    frozenset(source.name for source in SOURCES) | {LESSONS.name, PRACTICE_LESSONS.name, QUOTE_REVISIONS.name, NIB_ACTIVITIES.name},
)
PRODUCT_EXAMPLE_ACTIONS = {
    PORTFOLIO + "/kerf-keep/offcut-fit-challenge/": PORTFOLIO + "/kerf-keep/downloads/starter-pack/#files",
    PORTFOLIO + "/kerf-keep/sheet-order-challenge/": PORTFOLIO + "/kerf-keep/downloads/starter-pack/",
    PORTFOLIO + "/the-book-of-fullness/eclesiastes-en-siete-dias/": PORTFOLIO + "/the-book-of-fullness/eclesiastes-en-siete-dias/calendario.html",
    PORTFOLIO + "/chartreceipt-two-slides-one-workbook/": "https://chartreceipt-demo.idiego612.chatgpt.site/#deck-structure",
    PORTFOLIO + "/shelfrelay-stock-preview-challenge/": (
        PORTFOLIO + "/shelfrelay-woocommerce-stock/#compare-three-outcomes-for-an-existing-isbn"
    ),
    PORTFOLIO + "/localereceipt/": "https://www.agensi.io/skills/localereceipt-translation-update-handoff",
    PORTFOLIO + "/guidebranch/replay-a-corrected-answer/": "https://guidebranch-demo.idiego612.chatgpt.site/",
    PORTFOLIO + "/calcreceipt/identify-the-formula-error/": (
        PORTFOLIO + "/calcreceipt/#refresh-a-workbook-your-workflow-will-read"
    ),
    PORTFOLIO + "/kitgather/partial-shipment/": "https://www.agensi.io/skills/kitgather-kit-assembly-packing-handoff",
}
OFFICE_WALKTHROUGHS = frozenset(
    PORTFOLIO + "/products/" + route + "/" for route in (
        "access-file-extractor-demo", "calcreceipt-demo", "chartreceipt-demo",
        "reconcile-invoice-payment-walkthrough",
    )
)
OFFICE_EXAMPLES = frozenset({
    PORTFOLIO + "/calcreceipt/identify-the-formula-error/",
    PORTFOLIO + "/chartreceipt-two-slides-one-workbook/",
})
PRODUCT_UPDATES = Subscription(
    "products.xml",
    "products/",
    "Product releases and walkthroughs",
    "Product releases and walkthroughs from Israel Diego",
    "Product releases, worked examples, and videos from the developer and Reconcile channels.",
    frozenset(PRODUCT_REFERRALS) | {"Product walkthroughs", QUOTE_REVISIONS.name}
    | {source.name for source in PRODUCT_VIDEO_SOURCES},
)
OFFICE_UPDATES = Subscription(
    "office.xml",
    "office/",
    "Spreadsheet and Office file checks",
    "Spreadsheet and Office file checks from Israel Diego",
    "Try worked checks for Excel formulas, PowerPoint chart data, Access exports, and invoice reconciliation.",
    frozenset({RECONCILE.name, RECONCILE_VIDEOS.name}),
)
ECHOES_UPDATES = Subscription(
    "echoes.xml",
    "echoes/",
    "Echoes of Eden videos and reading guides",
    "Echoes of Eden releases",
    "Recent Echoes of Eden videos and reading guides.",
    frozenset({"Echoes of Eden"}),
)
LEARNING_UPDATES = Subscription(
    "learning.xml",
    "learning/",
    "Free learning",
    "Free Python, R, SQL, and web publishing lessons from Israel Diego",
    "Free worked lessons in Python, R, SQL, quantitative finance, and publishing with GitHub Pages.",
    frozenset({LESSONS.name, PRACTICE_LESSONS.name, R_TUTORIALS.name, FERMI_EXAMPLES.name, WEB_KIT.name, QUANT_NOTES.name}),
)
PYTHON_UPDATES = Subscription(
    "python.xml",
    "python/",
    "Python lessons",
    "Free Python practice notes by Israel Diego",
    "English-language Python exercises with worked examples and fictional data.",
    frozenset({LESSONS.name}),
)
R_UPDATES = Subscription(
    "r.xml",
    "r/",
    "Statistical learning in R",
    "Free statistical learning exercises in R by Israel Diego",
    "Run R examples on grouped validation, evaluating prediction error, and preventing forecast leakage.",
    frozenset({R_TUTORIALS.name}),
)
FINANCE_UPDATES = Subscription(
    "finance.xml",
    "finance/",
    "Quantitative finance lessons",
    "Free quantitative finance lessons from Israel Diego",
    "Try free lessons on portfolio simulation, rebalancing, realized volatility, and time-series validation.",
    frozenset({QUANT_NOTES.name}),
)
NIB_UPDATES = Subscription(
    "nib.xml",
    "nib/",
    "Nib app updates and family activities",
    f"{NIB_NAME} app updates and family activities",
    "Follow the latest US App Store release and free activities for families and classrooms.",
    frozenset({NIB_NAME, NIB_ACTIVITIES.name}),
)
BOOK_UPDATES = Subscription(
    "fullness.xml",
    "fullness/",
    "The Book of Fullness",
    "The Book of Fullness · English reader updates",
    "Follow English reading resources, author-attributed excerpts, and recommendations for reading groups.",
    frozenset({BOOK_READINGS.name}),
)
SPANISH_BOOK_UPDATES = Subscription(
    "plenitud.xml",
    "plenitud/",
    "El libro de la plenitud",
    "El libro de la plenitud · Novedades en español",
    "Sigue las novedades en español de El libro de la plenitud y sus recursos gratuitos de lectura.",
    frozenset({PORTFOLIO_UPDATES.name}),
    language="es",
)
SUBSCRIPTIONS = (
    ALL_UPDATES, PRODUCT_UPDATES, OFFICE_UPDATES, ECHOES_UPDATES, LEARNING_UPDATES, PYTHON_UPDATES,
    R_UPDATES, FINANCE_UPDATES, NIB_UPDATES, BOOK_UPDATES, SPANISH_BOOK_UPDATES,
)
EXAMPLE_COMMITS = "https://github.com/israeldi/flamingo-api-examples/commits/main/"
PRODUCT_FEED_LINKS = (
    ("ChartReceipt example updates", EXAMPLE_COMMITS + "chartreceipt.atom", "Atom"),
    ("GuideBranch example updates", EXAMPLE_COMMITS + "guidebranch.atom", "Atom"),
    ("ArchiveProof example updates", EXAMPLE_COMMITS + "archiveproof.atom", "Atom"),
    ("LocaleReceipt example updates", EXAMPLE_COMMITS + "localereceipt.atom", "Atom"),
    ("ShelfRelay connector updates", EXAMPLE_COMMITS + "integrations/woocommerce.atom", "Atom"),
    ("PatternCopy connector updates", EXAMPLE_COMMITS + "integrations/patterncopy-woocommerce.atom", "Atom"),
    ("Report Evidence Graph releases", REPORT_EVIDENCE_GRAPH.release_root + ".atom", "Atom"),
    ("Monthstack statement examples", MONTHSTACK_UPDATES, "Atom"),
)
LEARNING_FEED_LINKS = (
    ("Web Kit release notes", WEB_KIT.release_root + ".atom", "Atom"),
    ("Quant Lab interactive notes", PORTFOLIO + "/quantlab/feed.xml", "Atom"),
    ("Fermi worked examples", FERMI_FEED_URL, "Atom"),
    ("Full-text R tutorials", R_TUTORIALS_FEED_URL, "RSS"),
    ("Python workbook preview updates",
     "https://github.com/israeldi/israeldi/commits/main/python-data-science-workbook-preview.ipynb.atom", "Atom"),
)
OFFICE_FEED_LINKS = (
    ("ChartReceipt example revisions", EXAMPLE_COMMITS + "chartreceipt.atom", "Atom"),
    ("CalcReceipt example revisions", EXAMPLE_COMMITS + "calcreceipt.atom", "Atom"),
    ("Access export example revisions", EXAMPLE_COMMITS + "access-export-formats.atom", "Atom"),
    ("Reconcile release notes", RECONCILE.release_root + ".atom", "Atom"),
)
RELATED_FEED_LINKS = {
    PRODUCT_UPDATES: (("Spreadsheet and Office file checks", BASE + OFFICE_UPDATES.path, "Atom"), *PRODUCT_FEED_LINKS),
    OFFICE_UPDATES: OFFICE_FEED_LINKS,
    LEARNING_UPDATES: (
        ("Python practice notes", BASE + PYTHON_UPDATES.path, "Atom"),
        ("Statistical learning in R", BASE + R_UPDATES.path, "Atom"),
        ("Quantitative finance lessons", BASE + FINANCE_UPDATES.path, "Atom"),
        *LEARNING_FEED_LINKS,
    ),
    R_UPDATES: (("Full-text R tutorials", R_TUTORIALS_FEED_URL, "RSS"),),
    NIB_UPDATES: (("Follow changes to the pretend restaurant activity", NIB_ACTIVITIES.url, "Atom"),),
    BOOK_UPDATES: (("Novedades en español", BASE + SPANISH_BOOK_UPDATES.path, "Atom"),),
    FINANCE_UPDATES: (
        ("Quant Lab interactive notes", QUANT_NOTE_FEED, "Atom"),
        ("Portfolio rebalancing worksheet updates", PORTFOLIO_REBALANCING_REVISIONS.url, "Atom"),
    ),
}
GUMROAD_PROFILE = "https://diego612.gumroad.com/"
GUMROAD_SUBSCRIBE = GUMROAD_PROFILE + "subscribe"
ITCH_CREATOR = "https://idiego612.itch.io/"
GUMROAD_PRODUCT_SUBSCRIBER_CAMPAIGN = (
    "https://diego612.gumroad.com?utm_source=portfolio_release_feed&utm_medium=organic"
    "&utm_campaign=portfolio_subscription_catalog"
)
FOLLOW_LINKS = {
    OFFICE_UPDATES: (
        ("Compare Excel data inside PowerPoint charts", PORTFOLIO + "/powerpoint-excel-chart-checks/"),
        ("Try the free Reconcile invoice example", PRODUCT_REFERRALS["Reconcile"][0]),
        ("Download sample Access export files",
         "https://github.com/israeldi/flamingo-api-examples/tree/main/access-export-formats"),
        ("Watch the Reconcile spreadsheet tutorials", "https://www.youtube.com/playlist?list=PLYsdMVpLCJyg"),
        ("Watch the Excel and PowerPoint verification playlist", "https://www.youtube.com/playlist?list=PLHpNZnemhrbQ"),
    ),
    R_UPDATES: (
        ("Browse the R tutorials and download the practice kit", R_TUTORIALS.identity),
        ("Preview the Statistical Learning in R workbook", R_WORKBOOK[0]),
    ),
    FINANCE_UPDATES: (
        ("Browse Quant Lab workshops and notebooks", PORTFOLIO + "/quantlab/"),
        ("Try the free realized volatility exercise", QUANT_FINANCE[0]),
    ),
    BOOK_UPDATES: (
        ("Read the free Kindle sample", BOOK_SAMPLE),
        ("Open the free English group guide", BOOK_GROUP_GUIDE),
        ("View the Kindle edition", BOOK_EDITION),
        ("View the paperback edition", BOOK_PAPERBACK),
    ),
    SPANISH_BOOK_UPDATES: (
        ("Leer la muestra gratuita", SPANISH_BOOK_SITE + "samples/es/"),
        ("Abrir la guía para grupos de lectura", SPANISH_BOOK_SITE + "guides/es/"),
        ("Ver la edición Kindle en español", SPANISH_BOOK_SITE + "editions/es/"),
    ),
    PRODUCT_UPDATES: (
        ("Browse digital downloads on Gumroad", GUMROAD_PRODUCT_SUBSCRIBER_CAMPAIGN),
        ("Join the Gumroad email list", GUMROAD_SUBSCRIBE),
        ("Follow Reconcile and the Python workbook on itch.io", ITCH_CREATOR),
        ("Watch ONIX and WooCommerce demos on YouTube", "https://www.youtube.com/playlist?list=PLJHFK7xibq40"),
        ("Watch Excel and PowerPoint verification demos", "https://www.youtube.com/playlist?list=PLHpNZnemhrbQ"),
    ),
    ECHOES_UPDATES: (
        ("Echoes of Eden on YouTube", CHANNEL_URL),
        ("Echoes of Eden on Spotify", "https://open.spotify.com/show/1YejlUOoDaJ6uZk5ePK5Zy"),
        ("Browse the full-length videos and reading guides", ECHOES_ROOT + "video-directory/"),
        ("Find Spotify episodes by Scripture passage", ECHOES_ROOT + "spotify-episode-directory/"),
    ),
    PYTHON_UPDATES: (("Browse more free Python exercises",
                      PORTFOLIO + "/practice/python-data-science-exercises/#what-you-do-in-the-free-exercise"),),
    NIB_UPDATES: (
        ("Official Nib gameplay and parent support", NIB_SUPPORT),
        ("Download Nib’s printable restaurant menu", NIB_PRINTABLE_MENU),
    ),
    LEARNING_UPDATES: (
        ("Python and SQL newsletter on LinkedIn",
         "https://www.linkedin.com/newsletters/python-and-sql-practice-notes-7535889081625624576/"),
        ("Watch Python and SQL Practice on YouTube", "https://www.youtube.com/playlist?list=PLEGUnxBBDkmI"),
    ),
}


@dataclass(frozen=True)
class Entry:
    source: Source
    identifier: str
    url: str
    title: str
    updated: datetime
    published: datetime
    summary: str
    public_views: int | None = None
    views_observed_at: datetime | None = None
    walkthrough_action: tuple[str, str] | None = None
    embedded_video_id: str | None = None
    language: str = ""


def office_entry(item):
    return (item.source.name in OFFICE_UPDATES.sources
            or (item.source.name == "Product walkthroughs" and item.url in OFFICE_WALKTHROUGHS)
            or (item.source == PORTFOLIO_UPDATES and item.url in OFFICE_EXAMPLES))


def r_lesson_entry(item):
    return ((item.source == LESSONS and item.identifier in {R_HELD_OUT_RIGS, MONTE_CARLO_INTERVALS})
            or (item.source in (R_TUTORIALS, PORTFOLIO_UPDATES) and bool(R_TUTORIAL_ROUTE.fullmatch(item.url))))


def english_book_entry(item):
    return item.source == PORTFOLIO_UPDATES and (
        item.url == BOOK_ROOT
        or (bool(BOOK_OWNED_ROUTE.fullmatch(item.url))
            and item.language.split("-", 1)[0].casefold() == "en"
            and item.url != SPANISH_READING_PLAN)
    )


def spanish_book_entry(item):
    return item.source == PORTFOLIO_UPDATES and (
        item.url == SPANISH_READING_PLAN
        or (
            item.url.startswith(BOOK_ROOT)
            and item.language.split("-", 1)[0].casefold() == "es"
            and not {".", ".."}.intersection(unquote(urlsplit(item.url).path).split("/"))
        )
    )


# Keep the verified public book announcement when it rolls out of the recent portfolio feed.
BOOK_HOME_OBSERVED = datetime(2026, 12, 12, 18, 8, 17, tzinfo=timezone.utc)
BOOK_HOME_ENTRY = Entry(
    PORTFOLIO_UPDATES, BOOK_ROOT, BOOK_ROOT, BOOK_NAME, BOOK_HOME_OBSERVED, BOOK_HOME_OBSERVED,
    "Find the free sample, Kindle and paperback editions, a reading guide, and the author’s account of how the book was made.",
    language="en",
)


# Keep the evergreen reading-plan announcement once it leaves the primary feed's recent entries.
SPANISH_READING_PLAN_ENTRY = Entry(
    PORTFOLIO_UPDATES, SPANISH_READING_PLAN, SPANISH_READING_PLAN, "Siete días con Eclesiastés",
    datetime(2026, 12, 15, 12, 50, 2, tzinfo=timezone.utc),
    datetime(2026, 12, 15, 12, 50, 2, tzinfo=timezone.utc),
    "Elige una fecha y descarga siete lecturas para tu calendario. Cada día incluye una pregunta y un enlace a la lectura gratuita.",
    language="es",
)


def atom(name):
    return f"{{{ATOM}}}{name}"


def clip(text, maximum):
    return " ".join(text.split())[:maximum]


def bounded_text(node, name, maximum):
    return clip(node.findtext(atom(name), ""), maximum)


def timestamp(value):
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("Feed dates must specify a time zone")
    return result.astimezone(timezone.utc)


def github_revision_updated(source, repository, subscription, item_url, published):
    previous_url = BASE + subscription.path
    previous = Source("Previously published feed", previous_url, previous_url)
    commit_root = f"https://github.com/israeldi/{repository}/commit/"
    latest = datetime.now(timezone.utc) + timedelta(minutes=1)
    try:
        feed = ET.fromstring(fetch(source))
        if feed.tag != atom("feed") or feed.findtext(atom("id")) != source.identity:
            raise ValueError("The revision feed did not match the requested GitHub source")
        revisions = []
        for node in feed.findall(atom("entry")):
            commit = link_for(node).removeprefix(commit_root)
            if re.fullmatch(r"[0-9a-f]{40}", commit) and node.findtext(atom("id")) == (
                "tag:github.com,2008:Grit::Commit/" + commit
            ):
                updated = timestamp(node.findtext(atom("updated"), ""))
                if published <= updated <= latest:
                    revisions.append(updated)
        if revisions:
            return max(revisions)
    except (OSError, ValueError, ET.ParseError):
        pass
    # Preserve the last published revision date during a temporary source outage.
    try:
        feed = ET.fromstring(fetch(previous))
        if feed.tag == atom("feed") and feed.findtext(atom("id")) == previous.identity:
            for node in feed.findall(atom("entry")):
                if (node.findtext(atom("id")) == item_url and link_for(node) == item_url
                        and timestamp(node.findtext(atom("published"), "")) == published):
                    updated = timestamp(node.findtext(atom("updated"), ""))
                    if published <= updated <= latest:
                        return updated
    except (OSError, ValueError, ET.ParseError):
        pass
    return published


def quote_calculator_entry():
    published = timestamp("2026-12-15T03:59:33Z")
    updated = github_revision_updated(
        QUOTE_REVISIONS, "freelance-quote-preview", PRODUCT_UPDATES, QUOTE_CALCULATOR, published,
    )
    return Entry(
        QUOTE_REVISIONS, QUOTE_CALCULATOR, QUOTE_CALCULATOR, "Work through a fixed-price freelance quote",
        updated, published,
        "Change the hours, hourly rate, and deposit on a fictional project, then copy the fee, "
        "deposit, and remaining balance.",
        walkthrough_action=(
            PORTFOLIO + "/freelance-rate-proposal-calculator/#work-a-fixed-price-quote-in-a-spreadsheet",
            "Work through the quote in a spreadsheet",
        ),
    )


def runnable_lessons():
    yield Entry(
        LESSONS, MONTE_CARLO_INTERVALS, MONTE_CARLO_INTERVALS,
        "Does more Monte Carlo simulation make the range narrower?",
        timestamp("2026-12-15T14:58:38Z"), timestamp("2026-12-15T14:39:09Z"),
        "Change the number of fictional stock returns and compare the middle 95% of outcomes "
        "with the confidence interval for the average. Try the browser exercise or run it in Python or base R.",
    )
    for url, title, date, summary in (
        (
            PYTHON_INVOICE_REFERENCES,
            "Keep leading zeros in invoice references",
            "2026-12-15T14:01:48Z",
            "Run a small standard-library Python notebook to see why 000418 and 418 are different references. "
            "Then check why the separate five-dollar amount difference is unchanged.",
        ),
        (
            PYTHON_CSV_RECORDS,
            "Five physical lines, three CSV records",
            "2026-12-15T12:33:58Z",
            "Use Python’s csv.reader to count records when quoted fields span several lines."
            " Run the same fictional input in the browser or with the standard-library script.",
        ),
        (
            PYTHON_PANDAS_PIVOT,
            "Fix duplicate pivot keys after pandas concat",
            "2026-12-15T03:49:40Z",
            "Diagnose duplicate keys, then decide whether to aggregate rows or preserve each observation.",
        ),
        (
            R_HELD_OUT_RIGS,
            "Compare a random forest and linear regression on unseen rigs in R",
            "2026-12-15T03:57:08Z",
            "Compare both models with group-based validation and evaluate the selected model on held-out rigs.",
        ),
        (
            PYTHON_REALIZED_VOLATILITY,
            "Realized volatility from fictional price paths",
            "2026-12-15T04:10:00Z",
            "Run a Python example comparing realized volatility at 15-, 30-, and 60-minute sampling intervals.",
        ),
    ):
        published = timestamp(date)
        yield Entry(LESSONS, url, url, title, published, published, summary)
    published = timestamp("2026-12-15T08:17:25Z")
    updated = github_revision_updated(
        WEALTH_REVISIONS, "israeldi", LEARNING_UPDATES, WEALTH_EXERCISE, published,
    )
    yield Entry(
        LESSONS, WEALTH_EXERCISE, WEALTH_EXERCISE, "Follow an annual bill across two monthly budgets",
        updated, published,
        "Download a fictional budget and run a free Python exercise to see how January's reserve "
        "changes unassigned money and February's payment changes cash.",
    )


def applied_examples():
    for url, title, published, updated, summary in (
        (TIME_SERIES_LABEL_GAP, "Which rows can train the model?",
         "2026-12-15T13:42:48Z", "2026-12-15T13:42:48Z",
         "A row from day 5 looks old enough for a model that predicts before day 7 closes. "
         "What if the answer needs the day 7 close? Change the prediction day or label horizon "
         "in an interactive 12-day exercise and see which training rows are ready."),
        (SQL_MACHINE_COUNTS, "Why does an empty machine show one reading?",
         "2026-12-15T11:14:18Z", "2026-12-15T11:14:18Z",
         "Compare joined rows, reading records, and measured values in the same three-machine LEFT JOIN exercise."),
        (SQL_INVOICES, "Review matching payment amounts with different invoice references",
         "2026-12-15T02:38:06Z", "2026-12-15T04:19:16Z",
         "Compare two fictional CSV rows with the same amount and decide whether to clear the match."),
        (SQL_RETENTION, "Calculate day-seven retention with SQLite",
         "2026-12-06T17:19:32Z", "2026-12-12T10:13:46Z",
         "Build a cohort, handle duplicate events, and compare the query with a worked answer."),
        (MONTE_CARLO, "Monte Carlo Portfolio Simulation in R, MATLAB, and Python",
         "2026-12-12T23:06:50Z", "2026-12-12T23:06:50Z",
         "Follow the Monte Carlo study and download the original team ZIP with R, MATLAB, and Python scripts, data, the report, and figures."),
    ):
        yield Entry(PRACTICE_LESSONS, url, url, title, timestamp(updated), timestamp(published), summary)


def fetch(source):
    request = Request(source.url, headers={"User-Agent": "IsraelDiegoPortfolioFeed/1.0"})
    xml_types = {"application/atom+xml", "application/rss+xml", "application/xml", "text/xml"}
    json_types = {
        "apple": {"application/json", "text/javascript"},
        "github": {"application/json", "application/vnd.github+json"},
    }
    accepted = json_types.get(source.format, xml_types)
    for attempt in range(2):
        try:
            with urlopen(request, timeout=12) as response:
                if response.status != 200 or response.url != source.url:
                    raise ValueError("Unexpected feed destination or HTTP status")
                if response.headers.get_content_type() not in accepted:
                    raise ValueError("Unexpected feed media type")
                document = response.read(MAX_RESPONSE + 1)
            break
        except OSError as error:
            if attempt or isinstance(error, HTTPError) and error.code < 500 and error.code != 429:
                raise
            sleep(1)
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
    if source == R_TUTORIALS:
        return url == identifier and bool(R_TUTORIAL_ROUTE.fullmatch(url))
    if source.release_root:
        if not url.startswith(source.release_root + "/tag/") or address.query:
            return False
        tag = url.removeprefix(source.release_root + "/tag/")
        return bool(tag) and identifier == source.identity + tag
    if source.channel_id:
        video = entry.findtext(f"{{{YOUTUBE}}}videoId", "")
        return (entry.findtext(f"{{{YOUTUBE}}}channelId") == source.channel_id
                and identifier == f"yt:video:{video}" and valid_youtube_url(video, url))
    if source == MONTHSTACK:
        return (
            address.netloc == MONTHSTACK_HOST and not address.query
            and re.fullmatch(r"/[a-z0-9]+(?:-[a-z0-9]+)*/?", address.path) is not None
            and re.fullmatch(re.escape(MONTHSTACK_ENTRY_PREFIX) + r"[0-9]{4}:[a-z0-9]+(?:-[a-z0-9]+)*", identifier) is not None
        )
    if source == QUANT_NOTES and not re.fullmatch(r"/quantlab/notes/[a-z0-9]+(?:-[a-z0-9]+)*/", address.path):
        return False
    if source == FERMI_EXAMPLES and (not address.path.startswith("/quantlab/")
            or {".", ".."}.intersection(unquote(address.path).split("/"))):
        return False
    return (address.netloc == "israeldi.github.io" and address.path.startswith("/")
            and not address.path.startswith("//") and not address.query and identifier == url)


def valid_youtube_url(video, url):
    return bool(VIDEO_ID.fullmatch(video)) and url in (
        f"https://www.youtube.com/watch?v={video}", f"https://www.youtube.com/shorts/{video}",
    )


def product_video_allowed(source, video, published):
    return published >= PRODUCT_VIDEO_START or video in PRODUCT_VIDEO_ARCHIVE[source]


def product_video_action(source, video):
    if video in PRODUCT_VIDEO_ACTIONS:
        return PRODUCT_VIDEO_ACTIONS[video]
    if source == RECONCILE_VIDEOS:
        return RECONCILE_VIDEO_ACTION
    return None


def view_observation(value, observed, published):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,20}", value):
        return None, None
    if observed is None or not published <= observed <= datetime.now(timezone.utc) + timedelta(minutes=1):
        return None, None
    return int(value), observed


def parse(source, document):
    captured_at = datetime.now(timezone.utc)
    feed = ET.fromstring(document)
    if feed.tag != atom("feed"):
        raise ValueError("Expected an Atom feed")
    identity = feed.findtext(atom("id"))
    if source.channel_id:
        valid_identity = feed.findtext(f"{atom('author')}/{atom('uri')}") == source.identity
        if source in PRODUCT_VIDEO_SOURCES:
            valid_identity &= identity == "yt:channel:" + source.channel_id.removeprefix("UC")
    else:
        valid_identity = identity == source.identity
    if not valid_identity:
        raise ValueError("Source feed identity did not match")

    entries = []
    seen = set()
    for node in feed.findall(atom("entry")):
        identifier, url = node.findtext(atom("id"), ""), link_for(node)
        if source == QUANT_NOTES:
            if url != QUANT_VOLATILITY_NOTE and not any(
                category.get("term") == "quantitative-finance" for category in node.findall(atom("category"))
            ):
                continue
            # Jekyll uses the note path without its canonical trailing slash as the entry ID.
            if identifier == url.removesuffix("/"):
                identifier = url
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
        if source == MONTHSTACK and (not original or not published <= updated <= captured_at):
            raise ValueError("Invalid Monthstack publication dates")
        summary = (bounded_text(node, "summary", 380)
                   if source in (PORTFOLIO_UPDATES, FERMI_EXAMPLES, MONTHSTACK, QUANT_NOTES, R_TUTORIALS) else "")
        stats = node.find(f"./{{{MEDIA}}}group/{{{MEDIA}}}community/{{{MEDIA}}}statistics") if source.identity == CHANNEL_URL else None
        views, observed = view_observation(stats.get("views") if stats is not None else None, captured_at, published)
        action = None
        if source in PRODUCT_VIDEO_SOURCES:
            video = identifier.removeprefix("yt:video:")
            if not product_video_allowed(source, video, published):
                continue
            if not original or not published <= updated or published > captured_at:
                raise ValueError("Invalid product video publication dates")
            action = product_video_action(source, video)
        entries.append(Entry(source, identifier, url, title, updated, published, summary, views, observed,
                             walkthrough_action=action, language=node.get(XML_LANG, "")))
    if not entries and source not in PRODUCT_VIDEO_SOURCES:
        raise ValueError("The source feed returned no entries")
    return entries


def parse_github_releases(source, document):
    releases = json.loads(document)
    if not isinstance(releases, list):
        raise ValueError("Expected a public GitHub release list")
    prefix = source.release_root + "/tag/"
    for release in releases:
        if not isinstance(release, dict):
            raise ValueError("Invalid GitHub release record")
        if release.get("draft") is not False:
            continue
        if source in (WEB_KIT, REPORT_EVIDENCE_GRAPH) and release.get("prerelease") is not False:
            continue
        url = release.get("html_url", "")
        encoded_tag = url.removeprefix(prefix)
        identifier = source.identity + encoded_tag
        tag = release.get("tag_name")
        if not tag or unquote(encoded_tag) != tag or not valid_entry(source, None, identifier, url):
            raise ValueError("GitHub release did not match its repository and tag")
        original = timestamp(release.get("published_at") or "")
        updated = timestamp(release["updated_at"]) if release.get("updated_at") else original
        yield Entry(source, identifier, url, clip(release.get("name") or tag, 240), updated, original, "")


def retained_echoes(source, document):
    feed = ET.fromstring(document)
    expected = BASE + ECHOES_UPDATES.path
    self_links = [node.get("href") for node in feed.findall(atom("link")) if node.get("rel") == "self"]
    if (feed.tag != atom("feed") or feed.findtext(atom("id")) != expected or self_links != [expected]
            or feed.findtext(f"{atom('author')}/{atom('name')}") != "Israel Diego"):
        raise ValueError("Previous Echoes feed identity did not match")
    entries = []
    for node in feed.findall(atom("entry")):
        identifier = node.findtext(atom("id"), "")
        video = identifier.removeprefix("yt:video:")
        url = link_for(node)
        title = bounded_text(node, "title", 300)
        categories = [category.get("term") for category in node.findall(atom("category"))]
        if (identifier != f"yt:video:{video}" or not VIDEO_ID.fullmatch(video) or not title
                or categories != [source.name]
                or url not in (f"https://www.youtube.com/watch?v={video}", f"https://www.youtube.com/shorts/{video}")):
            raise ValueError("Invalid entry in the previous Echoes feed")
        updated = timestamp(node.findtext(atom("updated"), ""))
        published = timestamp(node.findtext(atom("published"), ""))
        observation = node.find(f"{{{OBSERVATIONS}}}views")
        values = (None, None)
        if observation is not None:
            try:
                values = view_observation(observation.text, timestamp(observation.get("observed-at", "")), published)
            except ValueError:
                pass
        guides = {link.get("href", "") for link in node.findall(atom("link"))
                  if link.get("rel") == "related" and link.get("title") == ECHOES_GUIDE_LABEL
                  and link.get("type") == "text/html"}
        guide = next(iter(guides)) if len(guides) == 1 else ""
        action = (guide, ECHOES_GUIDE_LABEL) if ECHOES_GUIDE_URL.fullmatch(guide) else None
        entries.append(Entry(source, identifier, url, title, updated, published, "", *values,
                             walkthrough_action=action))
    return entries


def bootstrap_echoes(source, entries):
    path = Path(__file__).with_name("echoes-public-views-baseline.json")
    baseline = json.loads(path.read_text())
    if baseline["source"] != source.url:
        raise ValueError("Public view baseline source did not match")
    observed = timestamp(baseline["observed_at"])
    rows = []
    for entry in entries:
        prior = baseline["videos"].get(entry.identifier.removeprefix("yt:video:"))
        if entry.views_observed_at is None and prior and timestamp(prior["published_at"]) == entry.published:
            count, at = view_observation(str(prior["views"]), observed, entry.published)
            entry = replace(entry, public_views=count, views_observed_at=at)
        rows.append(entry)
    return rows


def previous_product_entries(document):
    feed = ET.fromstring(document)
    expected = BASE + PRODUCT_UPDATES.path
    links = [node.get("href") for node in feed.findall(atom("link")) if node.get("rel") == "self"]
    if (feed.tag != atom("feed") or feed.findtext(atom("id")) != expected or links != [expected]
            or feed.findtext(f"{atom('author')}/{atom('name')}") != "Israel Diego"):
        raise ValueError("Previous product feed identity did not match")
    return feed.findall(atom("entry"))


def retained_github_releases(source, document):
    entries = []
    for node in previous_product_entries(document):
        identifier = node.findtext(atom("id"), "")
        if not identifier.startswith(source.identity):
            continue
        url = link_for(node)
        title = bounded_text(node, "title", 240)
        categories = [category.get("term") for category in node.findall(atom("category"))]
        updated = timestamp(node.findtext(atom("updated"), ""))
        published = timestamp(node.findtext(atom("published"), ""))
        if not title or categories != [source.name] or not valid_entry(source, node, identifier, url):
            raise ValueError("Invalid release in the previous product feed")
        entries.append(Entry(source, identifier, url, title, updated, published, ""))
    return entries


def retained_product_videos(source, document):
    entries = []
    now = datetime.now(timezone.utc)
    for node in previous_product_entries(document):
        categories = node.findall(atom("category"))
        if len(categories) != 1 or categories[0].get("term") != source.name:
            continue
        identifier = node.findtext(atom("id"), "")
        video = identifier.removeprefix("yt:video:")
        url = link_for(node)
        title = bounded_text(node, "title", 240)
        published = timestamp(node.findtext(atom("published"), ""))
        updated = timestamp(node.findtext(atom("updated"), ""))
        if (categories[0].get("scheme") != source.identity or identifier != f"yt:video:{video}"
                or not valid_youtube_url(video, url) or not title or not published <= updated or published > now
                or not product_video_allowed(source, video, published)):
            raise ValueError("Invalid video in the previous product feed")
        entries.append(Entry(source, identifier, url, title, updated, published, "",
                             walkthrough_action=product_video_action(source, video)))
    return entries


def collect_optional_learning(source, get, parser=parse):
    try:
        entries = list(parser(source, get(source)))
        if not entries or len({entry.identifier for entry in entries}) != len(entries):
            raise ValueError("Source returned a blank or duplicate entry list")
        return entries, False
    except (OSError, TypeError, ValueError, ET.ParseError) as error:
        print(f"{source.name}: source unavailable ({error})")

    prior_url = BASE + LEARNING_UPDATES.path
    try:
        prior = ET.fromstring(get(Source(LEARNING_UPDATES.label, prior_url, prior_url)))
        if (prior.tag != atom("feed") or prior.findtext(atom("id")) != prior_url
                or prior.findtext(f"{atom('author')}/{atom('name')}") != "Israel Diego"):
            raise ValueError("Previous learning feed identity did not match")
        retained = [node for node in prior.findall(atom("entry"))
                    if [tag.get("term") for tag in node.findall(atom("category"))] == [source.name]]
        if not retained:
            return [], True
        feed = ET.Element(atom("feed"))
        ET.SubElement(feed, atom("id")).text = source.identity
        if source == QUANT_NOTES:
            for node in retained:
                ET.SubElement(node, atom("category"), term="quantitative-finance")
        feed.extend(retained)
        return parse(source, ET.tostring(feed)), True
    except (OSError, TypeError, ValueError, ET.ParseError) as error:
        print(f"{source.name}: no verified prior entries available ({error})")
        return [], True


def collect_monthstack(get):
    try:
        return parse(MONTHSTACK, get(MONTHSTACK)), False
    except (OSError, TypeError, ValueError, ET.ParseError) as error:
        print(f"{MONTHSTACK.name}: release feed unavailable ({error})")
    previous = BASE + PRODUCT_UPDATES.path
    try:
        retained = [
            node for node in previous_product_entries(get(Source(MONTHSTACK.name, previous, previous)))
            if [category.get("term") for category in node.findall(atom("category"))] == [MONTHSTACK.name]
        ]
        feed = ET.Element(atom("feed"))
        ET.SubElement(feed, atom("id")).text = MONTHSTACK.identity
        feed.extend(retained)
        return parse(MONTHSTACK, ET.tostring(feed)), True
    except (OSError, TypeError, ValueError, ET.ParseError) as error:
        print(f"{MONTHSTACK.name}: no verified prior entries available ({error})")
        return [], True


def collect(source, parser):
    if source == MONTHSTACK:
        return collect_monthstack(fetch)
    if source in (FERMI_EXAMPLES, QUANT_NOTES, R_TUTORIALS):
        return collect_optional_learning(source, fetch, parser)
    try:
        return list(parser(source, fetch(source))), False
    except HTTPError as error:
        temporary = error.code == 429 or 500 <= error.code <= 599
        if source.identity == CHANNEL_URL and temporary:
            previous = BASE + ECHOES_UPDATES.path
            saved = fetch(Source(source.name, previous, previous))
            return bootstrap_echoes(source, retained_echoes(source, saved)), True
        rate_limited = error.code == 403 and (
            error.headers.get("X-RateLimit-Remaining") == "0" or error.headers.get("Retry-After")
        )
        if source.format == "github" and (temporary or rate_limited):
            previous = BASE + PRODUCT_UPDATES.path
            return retained_github_releases(source, fetch(Source(source.name, previous, previous))), True
        if source in PRODUCT_VIDEO_SOURCES and temporary:
            previous = BASE + PRODUCT_UPDATES.path
            return retained_product_videos(source, fetch(Source(source.name, previous, previous))), True
        raise


def owned_route(source, url):
    parsed = urlsplit(url)
    return (url.startswith(source.identity) and parsed.netloc == "israeldi.github.io"
            and parsed.scheme == "https" and not parsed.query and not parsed.fragment
            and not {".", ".."}.intersection(parsed.path.split("/")))


def parse_tutorials(source, document):
    feed = ET.fromstring(document)
    channel = feed.find("channel")
    if (feed.tag != "rss" or feed.get("version") != "2.0" or channel is None
            or channel.findtext("link") != source.identity
            or [link.get("href") for link in channel.findall(atom("link"))
                if link.get("rel") == "self"] != [source.url]):
        raise ValueError("R tutorial channel identity did not match")
    for node in channel.findall("item"):
        url = node.findtext("link", "")
        title = clip(node.findtext("title", ""), 240)
        if not title or url != node.findtext("guid") or not R_TUTORIAL_ROUTE.fullmatch(url):
            raise ValueError("Invalid R tutorial entry")
        published = parsedate_to_datetime(node.findtext("pubDate", ""))
        if published.tzinfo is None:
            raise ValueError("R tutorial publication time must carry a timezone")
        summary = clip(node.findtext("description", ""), 380)
        yield Entry(source, url, url, title, published, published, summary)


def parse_walkthroughs(source, document):
    sitemap = ET.fromstring(document)
    if sitemap.tag != f"{{{SITEMAP}}}urlset":
        raise ValueError("Invalid product video sitemap")
    for node in sitemap.findall(f"{{{SITEMAP}}}url"):
        url = node.findtext(f"{{{SITEMAP}}}loc", "")
        videos = node.findall(f"{{{VIDEO}}}video")
        if len(videos) != 1 or not owned_route(source, url):
            raise ValueError("Invalid product video page")
        video = videos[0]
        title = clip(video.findtext(f"{{{VIDEO}}}title", ""), 240)
        if not title:
            raise ValueError("Product video needs a public title")
        summary = clip(video.findtext(f"{{{VIDEO}}}description", ""), 380)
        published = timestamp(video.findtext(f"{{{VIDEO}}}publication_date", ""))
        player = video.findtext(f"{{{VIDEO}}}player_loc", "")
        match = YOUTUBE_EMBED.fullmatch(player)
        represented = match.group(1) if match else SELF_HOSTED_VIDEO_COMPANIONS.get(url)
        yield Entry(source, url, url, title, published, published, summary, embedded_video_id=represented)


def parse_echoes_guide_links(document):
    sitemap = ET.fromstring(document)
    if sitemap.tag != f"{{{SITEMAP}}}urlset":
        raise ValueError("Invalid Echoes video sitemap")
    by_video = {}
    by_guide = {}
    for node in sitemap.findall(f"{{{SITEMAP}}}url"):
        url = node.findtext(f"{{{SITEMAP}}}loc", "")
        videos = node.findall(f"{{{VIDEO}}}video")
        if not ECHOES_GUIDE_URL.fullmatch(url) or len(videos) != 1:
            continue
        player = videos[0].findtext(f"{{{VIDEO}}}player_loc", "")
        match = YOUTUBE_EMBED.fullmatch(player)
        if match:
            identifier = f"yt:video:{match.group(1)}"
            by_video.setdefault(identifier, set()).add(url)
            by_guide.setdefault(url, set()).add(identifier)
    return {identifier: (url, ECHOES_GUIDE_LABEL) for identifier, urls in by_video.items()
            if len(urls) == 1 for url in urls if len(by_guide[url]) == 1}


def parse_book_readings(document):
    sitemap = ET.fromstring(document)
    if sitemap.tag != f"{{{SITEMAP}}}urlset":
        raise ValueError("Invalid public reading sitemap")
    readings = {}
    now = datetime.now(timezone.utc)
    for node in sitemap.findall(f"{{{SITEMAP}}}url"):
        url = node.findtext(f"{{{SITEMAP}}}loc", "")
        videos = node.findall(f"{{{VIDEO}}}video")
        if len(videos) != 1 or not ECHOES_GUIDE_URL.fullmatch(url):
            continue
        video = videos[0]
        title = clip(video.findtext(f"{{{VIDEO}}}title", ""), 240)
        summary = clip(video.findtext(f"{{{VIDEO}}}description", ""), 380)
        if BOOK_NAME.casefold() not in title.casefold() or BOOK_AUTHOR_CREDIT not in summary.casefold():
            continue
        if not YOUTUBE_EMBED.fullmatch(video.findtext(f"{{{VIDEO}}}player_loc", "")):
            continue
        published = timestamp(video.findtext(f"{{{VIDEO}}}publication_date", ""))
        if published > now or url in readings:
            raise ValueError("Future or duplicate reading in the public sitemap")
        readings[url] = Entry(BOOK_READINGS, url, url, title, published, published, summary, language="en")
    return list(readings.values())


def collect_book_readings(get):
    try:
        return parse_book_readings(get(ECHOES_GUIDE_SITEMAP))
    except HTTPError as error:
        if error.code in (404, 410):
            return []
    except (OSError, ValueError, ET.ParseError):
        pass

    prior_url = BASE + BOOK_UPDATES.path
    try:
        prior = ET.fromstring(get(Source(BOOK_UPDATES.label, prior_url, prior_url)))
        if (prior.tag != atom("feed") or prior.findtext(atom("id")) != prior_url
                or prior.findtext(f"{atom('author')}/{atom('name')}") != "Israel Diego"):
            return []
        retained = {}
        for node in prior.findall(atom("entry")):
            url = link_for(node)
            title = bounded_text(node, "title", 240)
            summary = bounded_text(node, "summary", 380)
            if ([tag.get("term") for tag in node.findall(atom("category"))] != [BOOK_READINGS.name]
                    or node.findtext(atom("id")) != url or not ECHOES_GUIDE_URL.fullmatch(url)
                    or BOOK_NAME.casefold() not in title.casefold() or BOOK_AUTHOR_CREDIT not in summary.casefold()
                    or url in retained):
                continue
            published = timestamp(node.findtext(atom("published"), ""))
            updated = timestamp(node.findtext(atom("updated"), ""))
            if published <= updated <= datetime.now(timezone.utc):
                retained[url] = Entry(BOOK_READINGS, url, url, title, updated, published, summary, language="en")
        return list(retained.values())
    except (OSError, ValueError, ET.ParseError):
        return []


def collect_echoes_guide_links(source, get):
    try:
        return parse_echoes_guide_links(get(ECHOES_GUIDE_SITEMAP))
    except HTTPError as error:
        if error.code in (404, 410):
            return {}
        print(f"Echoes companion guides: source unavailable ({error})")
    except (OSError, ValueError, ET.ParseError) as error:
        print(f"Echoes companion guides: source unavailable ({error})")

    prior = BASE + ECHOES_UPDATES.path
    try:
        return {item.identifier: item.walkthrough_action
                for item in retained_echoes(source, get(Source(source.name, prior, prior)))
                if item.walkthrough_action}
    except (OSError, ValueError, ET.ParseError) as error:
        print(f"Echoes companion guides: no verified prior links ({error})")
        return {}


class WalkthroughAction(HTMLParser):
    def __init__(self, page_url, destination):
        super().__init__()
        self.page_url = page_url
        self.destination = destination
        self.parts = None
        self.label = None

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        href = attrs.get("href")
        if (tag == "a" and self.label is None and href and "hidden" not in attrs
                and attrs.get("aria-hidden") != "true" and urljoin(self.page_url, href) == self.destination):
            self.parts = []

    def handle_data(self, data):
        if self.parts is not None:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.parts is not None:
            self.label = clip("".join(self.parts), 140) or None
            self.parts = None


class NoWalkthroughRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def confirm_product_action(item):
    if item.source.name == "Product walkthroughs":
        destination = WALKTHROUGH_ACTIONS.get(urlsplit(item.url).path)
    elif item.source.name == "Portfolio":
        destination = PRODUCT_EXAMPLE_ACTIONS.get(item.url)
    else:
        return item
    if destination is None:
        return item
    request = Request(item.url, headers={"User-Agent": "IsraelDiegoPortfolioFeed/1.0", "Accept": "text/html"})
    try:
        with build_opener(NoWalkthroughRedirect()).open(request, timeout=8) as response:
            if (response.status != 200 or response.geturl() != item.url
                    or response.headers.get_content_type() != "text/html"):
                return item
            raw = response.read(MAX_WALKTHROUGH_HTML + 1)
        if len(raw) > MAX_WALKTHROUGH_HTML:
            return item
        action = WalkthroughAction(item.url, destination)
        action.feed(raw.decode("utf-8-sig"))
        action.close()
        if action.label:
            return replace(item, walkthrough_action=(destination, action.label))
    except (OSError, ValueError):
        pass
    return item


def parse_nib(source, document):
    lookup = json.loads(document)
    records = lookup.get("results", [])
    if lookup.get("resultCount") != 1 or len(records) != 1:
        raise ValueError("Expected one App Store listing for Nib")
    app = records[0]
    store = "https://apps.apple.com/us/app/nibs-little-kitchen/id" + str(NIB_ID)
    version = app.get("version", "")
    if (app.get("trackId") != NIB_ID or app.get("bundleId") != source.identity
            or app.get("sellerName") != "Israel Diego" or app.get("trackViewUrl", "").split("?", 1)[0] != store
            or not re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,2}", version)):
        raise ValueError("Nib App Store listing identity did not match")
    published = timestamp(app.get("currentVersionReleaseDate", ""))
    title = f"{NIB_NAME} {version} for iPhone and iPad"
    return [Entry(source, store + "#version-" + version, store, title, published, published, "Available on the App Store.")]


def referral_link(destination, label):
    return f'<p><a href="{escape(destination)}">{escape(label)}</a>.</p>'


def learning_referral(item):
    if item.identifier == MONTE_CARLO_INTERVALS:
        return MONTE_CARLO_INTERVALS + "#run-the-example", "Run the example in Python or base R"
    if r_lesson_entry(item):
        return R_WORKBOOK
    if item.source == WEB_KIT:
        return PRODUCT_REFERRALS[WEB_KIT.name]
    return LEARNING_REFERRALS.get(item.identifier)


def entry_referral(item, subscription):
    referral = None
    if subscription in (ALL_UPDATES, PRODUCT_UPDATES, OFFICE_UPDATES, NIB_UPDATES):
        referral = item.walkthrough_action or PRODUCT_REFERRALS.get(item.source.name)
    if subscription in (ECHOES_UPDATES, SPANISH_BOOK_UPDATES):
        referral = item.walkthrough_action
    if subscription == BOOK_UPDATES:
        referral = (BOOK_SAMPLE, "Read the free sample of The Book of Fullness")
    if referral is None and subscription in (ALL_UPDATES, LEARNING_UPDATES, PYTHON_UPDATES, R_UPDATES, FINANCE_UPDATES):
        referral = learning_referral(item)
    return referral


def entry_referrals(item, subscription, *, include_default=True):
    referral = entry_referral(item, subscription) if include_default else item.walkthrough_action
    referrals = (referral,) if referral else ()
    if subscription == ALL_UPDATES and item.identifier == BOOK_ROOT:
        return (*referrals, *BOOK_READING_GUIDES)
    return referrals


def entry_description(item, referrals):
    summary = f"<p>{escape(item.summary)}</p>" if item.summary else ""
    return summary + "".join(referral_link(*referral) for referral in referrals)


def add_collection_related_links(parent, subscription):
    for label, url, kind in RELATED_FEED_LINKS.get(subscription, ()):
        ET.SubElement(parent, atom("link"), rel="related", href=url, title=label,
                      type=f"application/{kind.lower()}+xml")
    for label, url in FOLLOW_LINKS.get(subscription, ()):
        ET.SubElement(parent, atom("link"), rel="related", href=url, title=label, type="text/html")
    if subscription == NIB_UPDATES:
        ET.SubElement(parent, atom("link"), rel="related", href=NIB_PHONE_PREVIEW,
                      title=NIB_PHONE_PREVIEW_LABEL, type="text/html")


def atom_document(entries, subscription):
    ET.register_namespace("", ATOM)
    ET.register_namespace("views", OBSERVATIONS)
    feed = ET.Element(atom("feed"))
    if subscription.language != "en" or subscription == PYTHON_UPDATES:
        feed.set(XML_LANG, subscription.language)
    ET.SubElement(feed, atom("title")).text = subscription.title
    ET.SubElement(feed, atom("subtitle")).text = subscription.description
    address = BASE + subscription.path
    ET.SubElement(feed, atom("id")).text = address
    ET.SubElement(feed, atom("updated")).text = max(item.updated for item in entries).isoformat()
    author = ET.SubElement(feed, atom("author"))
    ET.SubElement(author, atom("name")).text = "Israel Diego"
    ET.SubElement(feed, atom("link"), rel="self", href=address, type="application/atom+xml")
    ET.SubElement(feed, atom("link"), rel="alternate", href=BASE + subscription.landing, type="text/html")
    add_collection_related_links(feed, subscription)
    for item in entries:
        entry = ET.SubElement(feed, atom("entry"))
        ET.SubElement(entry, atom("id")).text = item.identifier
        ET.SubElement(entry, atom("title")).text = item.title
        ET.SubElement(entry, atom("published")).text = item.published.isoformat()
        ET.SubElement(entry, atom("updated")).text = item.updated.isoformat()
        ET.SubElement(entry, atom("link"), rel="alternate", href=item.url, type="text/html")
        category = ET.SubElement(entry, atom("category"), term=item.source.name)
        if item.source in PRODUCT_VIDEO_SOURCES:
            category.set("scheme", item.source.identity)
        if item.summary:
            ET.SubElement(entry, atom("summary"), type="text").text = item.summary
        referrals = entry_referrals(item, subscription)
        for destination, label in referrals:
            ET.SubElement(entry, atom("link"), rel="related", href=destination, title=label, type="text/html")
        if referrals:
            ET.SubElement(entry, atom("content"), type="html").text = entry_description(item, referrals)
        if subscription == ECHOES_UPDATES and item.public_views is not None and item.views_observed_at is not None:
            ET.SubElement(entry, f"{{{OBSERVATIONS}}}views", {"observed-at": item.views_observed_at.isoformat()}).text = str(item.public_views)
    ET.indent(feed)
    return ET.tostring(feed, encoding="utf-8", xml_declaration=True)


def rss_path(subscription):
    if subscription == ALL_UPDATES:
        return "rss.xml"
    return subscription.path.removesuffix(".xml") + "-rss.xml"


def rss_document(entries, subscription):
    ET.register_namespace("atom", ATOM)
    feed = ET.Element("rss", version="2.0")
    channel = ET.SubElement(feed, "channel")
    ET.SubElement(channel, "title").text = subscription.title
    ET.SubElement(channel, "link").text = BASE + subscription.landing
    ET.SubElement(channel, "description").text = subscription.description
    ET.SubElement(channel, "language").text = subscription.language
    latest = max(item.updated for item in entries)
    ET.SubElement(channel, "lastBuildDate").text = format_datetime(latest.astimezone(timezone.utc), usegmt=True)
    ET.SubElement(channel, atom("link"), rel="self", href=BASE + rss_path(subscription), type="application/rss+xml")
    add_collection_related_links(channel, subscription)
    for item in entries:
        entry = ET.SubElement(channel, "item")
        ET.SubElement(entry, "title").text = item.title
        ET.SubElement(entry, "link").text = item.url
        ET.SubElement(entry, "guid", isPermaLink="false").text = item.identifier
        ET.SubElement(entry, "pubDate").text = format_datetime(item.published.astimezone(timezone.utc), usegmt=True)
        ET.SubElement(entry, "category").text = item.source.name
        description = entry_description(item, entry_referrals(item, subscription))
        if description:
            ET.SubElement(entry, "description").text = description
    ET.indent(feed)
    return ET.tostring(feed, encoding="utf-8", xml_declaration=True)


def subscription_list():
    outline = ET.Element("opml", version="2.0")
    ET.SubElement(ET.SubElement(outline, "head"), "title").text = "Feeds from Israel Diego"
    body = ET.SubElement(outline, "body")
    for feed in (PRODUCT_UPDATES, ECHOES_UPDATES, LEARNING_UPDATES):
        ET.SubElement(body, "outline", text=feed.label, title=feed.title, type="rss",
                      xmlUrl=BASE + feed.path, htmlUrl=BASE + feed.landing)
    ET.indent(outline)
    return ET.tostring(outline, encoding="utf-8", xml_declaration=True)


def feed_link(address, label, kind, *, language="en"):
    copy_label = f"Copiar el enlace {kind} de {label}" if language == "es" else f"Copy {label} {kind} feed URL"
    copy_text = "Copiar enlace" if language == "es" else "Copy URL"
    return (f'<span class="feed-link"><a href="{escape(address)}">{escape(label)} ({kind})</a>'
            f' <button class="feed-copy" type="button" aria-label="{escape(copy_label)}" hidden>{copy_text}</button></span>')


def html_document(entries, subscription, *, echoes_retained=False, releases_retained=False,
                  product_videos_retained=False):
    spanish = subscription == SPANISH_BOOK_UPDATES
    groups = []
    for source in (*SOURCES, LESSONS, PRACTICE_LESSONS, QUOTE_REVISIONS, BOOK_READINGS, NIB_ACTIVITIES):
        rows = []
        for item in (item for item in entries if item.source == source):
            day = item.published.date()
            summary = f"<p>{escape(item.summary)}</p>" if item.summary else ""
            include_default = subscription in (
                OFFICE_UPDATES, LEARNING_UPDATES, PYTHON_UPDATES, R_UPDATES, FINANCE_UPDATES, BOOK_UPDATES,
            )
            referrals = entry_referrals(item, subscription, include_default=include_default)
            next_step = "".join(referral_link(*referral) for referral in referrals)
            displayed_date = f"{day.day:02d}/{day.month:02d}/{day.year}" if spanish else f"{day:%b %d, %Y}"
            rows.append(f'<li><time datetime="{day}">{displayed_date}</time> '
                        f'<a href="{escape(item.url)}">{escape(item.title)}</a>{summary}{next_step}</li>')
        if rows:
            referral = ""
            if subscription in (PRODUCT_UPDATES, NIB_UPDATES) and source.name in PRODUCT_REFERRALS:
                referral = referral_link(*PRODUCT_REFERRALS[source.name])
            heading = "Novedades del libro" if spanish else source.name
            groups.append(f"<section><h2>{escape(heading)}</h2>{referral}<ul>{''.join(rows)}</ul></section>")
    address = BASE + subscription.landing
    echoes_notice = ('<p role="status">Showing previously published Echoes videos while the YouTube feed is temporarily unavailable.</p>'
                     if echoes_retained and subscription in (ALL_UPDATES, ECHOES_UPDATES) else "")
    release_notice = (
        '<p role="status">Some product releases and worked examples use previously published information while their sources recover.</p>'
        if releases_retained and subscription in (ALL_UPDATES, PRODUCT_UPDATES, OFFICE_UPDATES, LEARNING_UPDATES) else ""
    )
    video_notice = (
        '<p role="status">Some product videos show the last published information while a YouTube feed is temporarily unavailable.</p>'
        if product_videos_retained and subscription in (ALL_UPDATES, PRODUCT_UPDATES, OFFICE_UPDATES) else ""
    )
    title = escape(subscription.title)
    description = escape(subscription.description)
    nib_preview = referral_link(NIB_PHONE_PREVIEW, NIB_PHONE_PREVIEW_LABEL) if subscription == NIB_UPDATES else ""
    available = SUBSCRIPTIONS if subscription == ALL_UPDATES else (subscription,)
    autodiscovery = "\n".join(
        f'<link rel="alternate" href="{BASE}{feed.path}" type="application/atom+xml" '
        f'title="{escape(feed.title)}">'
        for feed in available
    )
    autodiscovery += "\n" + "\n".join(
        f'<link rel="alternate" href="{BASE}{rss_path(feed)}" type="application/rss+xml" '
        f'title="{escape(feed.title)} (RSS)">'
        for feed in available
    )
    collections = []
    for feed in SUBSCRIPTIONS:
        current = ' aria-current="page"' if feed == subscription else ""
        collections.append(f'<a href="{BASE}{feed.landing}"{current}>{escape(feed.label)}</a>')
    if spanish:
        collections = [f'<a lang="en" href="{BASE}">All portfolio updates</a>']
    feeds = [feed_link(BASE + feed.path, feed.label, "Atom", language=subscription.language) for feed in available]
    rss_options = ""
    if subscription == ALL_UPDATES:
        rss_links = "\n".join(feed_link(BASE + rss_path(feed), feed.label, "RSS") for feed in available)
        rss_options = f'<details><summary>RSS feed addresses</summary><nav aria-label="RSS feeds">{rss_links}</nav></details>'
    else:
        feeds.append(feed_link(BASE + rss_path(subscription), subscription.label, "RSS", language=subscription.language))
    extra_feeds = LEARNING_FEED_LINKS if subscription == ALL_UPDATES else (
        RELATED_FEED_LINKS.get(subscription, ())
        if subscription in (OFFICE_UPDATES, LEARNING_UPDATES, R_UPDATES, FINANCE_UPDATES, NIB_UPDATES, BOOK_UPDATES) else ()
    )
    feeds.extend(feed_link(url, label, kind) for label, url, kind in extra_feeds)
    individual_product_feeds = ""
    if subscription == PRODUCT_UPDATES:
        product_links = "\n".join(feed_link(url, label, kind) for label, url, kind in PRODUCT_FEED_LINKS)
        individual_product_feeds = ("<details><summary>Follow individual products</summary>"
                                    f'<nav aria-label="Individual product feeds">{product_links}</nav></details>')
    subscription_bundle = ""
    if subscription == ALL_UPDATES:
        subscription_bundle = (
            f'<p><a href="{BASE}subscriptions.opml" download="israel-diego-feeds.opml">Download the three topic feeds (OPML)</a>. '
            'Import the file in your feed reader to follow products, Echoes of Eden, and free lessons.</p>'
        )
    offers_subscription = ""
    if subscription in (ALL_UPDATES, PRODUCT_UPDATES):
        calendar_url = BASE + OFFERS_CALENDAR
        offers_subscription = (
            '<p>Follow verified sale dates in your calendar. '
            + feed_link(calendar_url, "Offers calendar", "iCalendar")
            + ' Add the URL as a calendar subscription to receive updates.</p>'
        )
    collection_links = "\n".join(collections)
    feed_links = "\n".join(feeds)
    routes = ((
        (label, GUMROAD_PROFILE if url == GUMROAD_PRODUCT_SUBSCRIBER_CAMPAIGN else url)
        for topic, links in FOLLOW_LINKS.items() if topic != SPANISH_BOOK_UPDATES for label, url in links
    ) if subscription == ALL_UPDATES else FOLLOW_LINKS[subscription])
    platform_links = "\n".join(f'<a href="{escape(url)}">{escape(label)}</a>' for label, url in routes)
    source_links = (
        f'<a href="{SPANISH_READING_PLAN}">Siete días con Eclesiastés</a>\n'
        f'<a href="{SPANISH_BOOK_SITE}editions/es/">Edición en español</a>'
        if spanish else
        f'<a href="{PORTFOLIO}/products/">Products and free resources</a>\n'
        f'<a href="{PORTFOLIO}/echoes-of-eden/">Echoes of Eden</a>'
    )
    source_label = "Recursos del libro" if spanish else "Source sites"
    collections_label = "Colecciones" if spanish else "Collections"
    feeds_label = "Suscribirse en un lector de noticias" if spanish else "Subscribe in a feed reader"
    platform_label = "Seguir leyendo" if spanish else "Follow on other platforms"
    author_image_label = "Retrato de Israel Diego" if spanish else "Portrait of Israel Diego"
    return f"""<!doctype html>
<html lang="{subscription.language}">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{description}">
<link rel="canonical" href="{address}">
{autodiscovery}
<meta property="og:type" content="website">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{description}">
<meta property="og:url" content="{address}">
<meta property="og:image" content="{SHARE_IMAGE}">
<meta property="og:image:alt" content="{author_image_label}">
<meta name="twitter:card" content="summary">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{description}">
<meta name="twitter:image" content="{SHARE_IMAGE}">
<script src="{BASE}copy-feed.js" defer></script>
<style>
:root {{ color-scheme: light dark; font: 100%/1.55 system-ui, sans-serif; }}
body {{ margin: 0; }}
main {{ max-width: 62rem; padding: 2rem clamp(1rem,4vw,3rem); margin: auto; }}
h1 {{ font: 700 clamp(2rem,5vw,3.2rem)/1.15 Georgia, serif; margin: 1.4rem 0 .4rem; }}
h2 {{ font: 700 1.45rem Georgia, serif; }}
nav {{ display: flex; flex-wrap: wrap; gap: .5rem 1.3rem; }}
.platform-links {{ margin-top: .8rem; }}
section {{ border-top: 1px solid currentColor; margin: 1.8rem 0; }}
ul {{ padding-left: 1.2rem; }}
li {{ margin: .55rem 0; }}
li p {{ margin: .15rem 0 .75rem; }}
time {{ font-variant-numeric: tabular-nums; font-size: .85rem; margin-right: .6rem; }}
a {{ text-underline-offset: .15em; }}
.feed-link {{ display: inline-flex; align-items: baseline; flex-wrap: wrap; gap: .3rem .55rem; }}
.feed-copy {{ font: inherit; font-size: .85rem; padding: .15rem .45rem; }}
#feed-status:empty {{ display: none; }}
</style>
<main>
<nav aria-label="{source_label}">
{source_links}
</nav>
<h1>{title}</h1>
<p>{description}</p>
{nib_preview}
{echoes_notice}
{release_notice}
{video_notice}
<nav aria-label="{collections_label}">
{collection_links}
</nav>
<nav aria-label="{feeds_label}">
{feed_links}
</nav>
{rss_options}
{individual_product_feeds}
{subscription_bundle}
{offers_subscription}
<p id="feed-status" role="status" aria-live="polite"></p>
<nav class="platform-links" aria-label="{platform_label}">
{platform_links}
</nav>
{''.join(groups)}
</main>
</html>
"""


def sitemap_document(freshness):
    ET.register_namespace("", SITEMAP)
    root = ET.Element(f"{{{SITEMAP}}}urlset")
    for subscription in SUBSCRIPTIONS:
        url = ET.SubElement(root, f"{{{SITEMAP}}}url")
        canonical = BASE + subscription.landing
        ET.SubElement(url, f"{{{SITEMAP}}}loc").text = canonical
        lastmod = freshness[canonical]["lastmod"]
        if lastmod:
            ET.SubElement(url, f"{{{SITEMAP}}}lastmod").text = lastmod
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def main():
    entries = {item.identifier: item for item in (*runnable_lessons(), *applied_examples())}
    activity_published = timestamp("2026-12-15T15:06:18Z")
    activity_updated = github_revision_updated(
        NIB_ACTIVITIES, "nibs-little-kitchen-support", NIB_UPDATES, NIB_ORDERS_ACTIVITY, activity_published,
    )
    entries[NIB_ORDERS_ACTIVITY] = Entry(
        NIB_ACTIVITIES, NIB_ORDERS_ACTIVITY, NIB_ORDERS_ACTIVITY, "Take a pretend restaurant order with Nib",
        activity_updated, activity_published,
        "Take turns ordering and repeating two foods. Play aloud or use the free printable order cards.",
        walkthrough_action=(NIB_PRINTABLE_MENU, "Open the matching printable restaurant menu"),
    )
    published = timestamp("2026-12-15T13:52:42Z")
    updated = github_revision_updated(
        PORTFOLIO_REBALANCING_REVISIONS, "bookdown", FINANCE_UPDATES, PORTFOLIO_REBALANCING, published,
    )
    entries[PORTFOLIO_REBALANCING] = Entry(
        PRACTICE_LESSONS, PORTFOLIO_REBALANCING, PORTFOLIO_REBALANCING,
        "What changes when you rebalance daily?", updated, published,
        "Change four fictional daily returns and compare fixed daily weights with buy-and-hold.",
    )
    parsers = {"atom": parse, "sitemap": parse_walkthroughs, "rss": parse_tutorials,
               "apple": parse_nib, "github": parse_github_releases}
    echoes_retained = False
    releases_retained = False
    product_videos_retained = False
    finance_note_ids = set()
    for source in SOURCES:
        try:
            parsed, retained = collect(source, parsers[source.format])
            if source.identity == CHANNEL_URL:
                guides = collect_echoes_guide_links(source, fetch)
                guides.setdefault(
                    "yt:video:9SvsoSdtjAc", (ECHOES_ROOT + "why-did-jesus-wait/", ECHOES_GUIDE_LABEL),
                )
                guides.setdefault(
                    "yt:video:eNNQdRpHq64", (ECHOES_ROOT + "the-raising-of-lazarus/", ECHOES_GUIDE_LABEL),
                )
                parsed = [replace(item, walkthrough_action=guides.get(item.identifier)) for item in parsed]
            if retained:
                echoes_retained |= source.identity == CHANNEL_URL
                releases_retained |= source.format == "github" or source == MONTHSTACK
                product_videos_retained |= source in PRODUCT_VIDEO_SOURCES and bool(parsed)
                if parsed:
                    print(f"{source.name}: retained previously published entries during source unavailability")
            if ((not parsed and source not in (*PRODUCT_VIDEO_SOURCES, FERMI_EXAMPLES, REPORT_EVIDENCE_GRAPH,
                                               MONTHSTACK, QUANT_NOTES, R_TUTORIALS))
                    or len({item.identifier for item in parsed}) != len(parsed)):
                raise ValueError("Source returned a blank or duplicate entry list")
            if source == QUANT_NOTES:
                finance_note_ids.update(item.identifier for item in parsed)
            for item in parsed:
                earlier = entries.get(item.identifier)
                if earlier and earlier.url != item.url:
                    raise ValueError("Conflicting stable item identity")
                if item.source == R_TUTORIALS and earlier and earlier.source == PORTFOLIO_UPDATES:
                    # Keep the dedicated feed's original date even after a newer portfolio edit.
                    entries[item.identifier] = replace(
                        earlier if earlier.updated > item.updated else item,
                        source=R_TUTORIALS, published=item.published,
                    )
                elif not earlier or item.updated > earlier.updated:
                    entries[item.identifier] = item
        except (OSError, TypeError, ValueError, ET.ParseError) as error:
            if source in PRODUCT_VIDEO_SOURCES:
                print(f"{source.name}: source unavailable ({error}); other sources will still publish")
                continue
            raise SystemExit(f"{source.name}: {error}") from error
    quote = quote_calculator_entry()
    entries[quote.identifier] = quote
    walkthroughs = [item for item in entries.values() if item.source.name == "Product walkthroughs"]
    for item in walkthroughs:
        if item.embedded_video_id:
            identifier = f"yt:video:{item.embedded_video_id}"
            duplicate = entries.get(identifier)
            if duplicate and duplicate.source in PRODUCT_VIDEO_SOURCES:
                entries.pop(identifier)
    examples = [item for item in entries.values()
                if item.source.name == "Portfolio" and item.url in PRODUCT_EXAMPLE_ACTIONS]
    with ThreadPoolExecutor(max_workers=5) as pool:
        confirmed = list(pool.map(confirm_product_action, [*walkthroughs, *examples]))
    for item in confirmed:
        entries[item.identifier] = item
    print(f"Product videos and examples with a confirmed next step: "
          f"{sum(bool(item.walkthrough_action) for item in confirmed)}/{len(confirmed)}")
    notice = offer_notice(datetime.now(timezone.utc))
    if notice:
        title, summary, revised = notice
        entries[SALE_PAGE] = Entry(RECONCILE, SALE_PAGE, SALE_PAGE, title, revised, ANNOUNCED, summary,
                                   walkthrough_action=(TRIAL_PAGE, "Try the free Reconcile example"))
    ordered = sorted(entries.values(), key=lambda item: (item.published, item.identifier), reverse=True)
    output = Path("_site")
    output.mkdir(exist_ok=True)
    documents = {
        output / "subscriptions.opml": subscription_list(),
        output / OFFERS_CALENDAR: calendar_document(notice[1] if notice else None),
        output / "copy-feed.js": Path(__file__).with_name("copy-feed.js").read_bytes(),
    }
    pages = {}
    for subscription in SUBSCRIPTIONS:
        if subscription == SPANISH_BOOK_UPDATES:
            selected = [item for item in ordered if spanish_book_entry(item)]
            if not any(item.identifier == SPANISH_READING_PLAN for item in selected):
                selected.append(confirm_product_action(SPANISH_READING_PLAN_ENTRY))
                selected.sort(key=lambda item: (item.published, item.identifier), reverse=True)
        elif subscription == BOOK_UPDATES:
            selected = [item for item in ordered if english_book_entry(item) and item.url != BOOK_ROOT]
            home = entries.get(BOOK_ROOT, BOOK_HOME_ENTRY)
            selected.append(replace(home, published=min(home.published, BOOK_HOME_OBSERVED)))
            selected.extend(collect_book_readings(fetch))
            selected.sort(key=lambda item: (item.published, item.identifier), reverse=True)
        elif subscription == OFFICE_UPDATES:
            selected = [item for item in ordered if office_entry(item)]
        elif subscription == PYTHON_UPDATES:
            selected = [item for item in ordered if item.source == LESSONS and item.identifier in PYTHON_LESSON_IDS]
        elif subscription == R_UPDATES:
            selected = [item for item in ordered if r_lesson_entry(item)]
        elif subscription == FINANCE_UPDATES:
            finance_ids = FINANCE_LESSON_IDS | finance_note_ids
            selected = [item for item in ordered if item.identifier in finance_ids]
        else:
            selected = [item for item in ordered if item.source.name in subscription.sources
                        or (subscription == LEARNING_UPDATES and (item.identifier == MONTE_CARLO or r_lesson_entry(item)))
                        or (subscription == ECHOES_UPDATES and item.source == PORTFOLIO_UPDATES
                            and item.url == ECHOES_YEAR_END_GUIDE)
                        or (subscription == PRODUCT_UPDATES and item.source.name == "Portfolio"
                            and item.url in PRODUCT_EXAMPLE_ACTIONS)]
        if not selected:
            raise SystemExit(f"{subscription.title} would publish an empty feed")
        documents[output / subscription.path] = atom_document(selected, subscription)
        documents[output / rss_path(subscription)] = rss_document(selected, subscription)
        html = html_document(
            selected, subscription, echoes_retained=echoes_retained, releases_retained=releases_retained,
            product_videos_retained=product_videos_retained
        )
        pages[BASE + subscription.landing] = html
        documents[output / subscription.landing / "index.html"] = html.encode("utf-8")
    today = datetime.now(timezone.utc).date()
    old, allow_changed_dates = previous_records(BASE, today)
    freshness = update_records(pages, old, today, allow_changed_dates)
    documents[output / "sitemap.xml"] = sitemap_document(freshness)
    documents[output / STATE_FILE] = (json.dumps({"schema": 1, "pages": freshness}, indent=2) + "\n").encode("utf-8")
    for path, document in documents.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(document)
    for source in SOURCES:
        print(f"{source.name}: {sum(item.source == source for item in ordered)} entries")


if __name__ == "__main__":
    main()
