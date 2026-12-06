#!/usr/bin/env python3
"""Regenerate feed.xml (the "What's New" RSS feed) from page metadata.

Original Python, standard library only. Written 2026-12-05 because the
older generator (tools/build-sitemap.mjs) caps the feed at 25 items and
would silently drop items from the verified 27-item feed. This script:

  - keeps EVERY item already in feed.xml (history is never dropped);
  - refreshes each item's title and description from its own page's
    <title> and meta description, so the feed cannot silently go stale
    when a page's wording changes;
  - adds any page listed in FEED_PAGES that is not in the feed yet,
    reading its title/description from the page itself;
  - adds the Top 100 chart entry, dated from hot100-live.json's own
    "updated" field, with the chart's plain subtitle (the wording of
    hot-100.html's meta description) in its description;
  - sorts newest first, caps at 50 items, and sets lastBuildDate to the
    newest item's date. Re-running on an unchanged tree changes nothing.

Usage: python3 tools/build-feed.py [--check]
With --check, report what would change and write nothing.
"""
import email.utils
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOST = "https://bareboard.org"
FEED_FILE = ROOT / "feed.xml"
CAP = 50

# Editorial additions: [page path, RFC-822 pubDate]. Add pages here when
# they ship; never remove old entries (existing feed items are kept).
FEED_PAGES = [
    ["pmd-q6-edge-3.html", "Wed, 11 Nov 2026 00:00:00 +0000"],
    ["gpu-repair.html", "Wed, 11 Nov 2026 00:00:00 +0000"],
    ["pmd-exploded.html", "Wed, 11 Nov 2026 00:00:00 +0000"],
    ["pmd-batteries.html", "Wed, 11 Nov 2026 00:00:00 +0000"],
    ["pmd-control.html", "Wed, 11 Nov 2026 00:00:00 +0000"],
    ["library-hub.html", "Wed, 11 Nov 2026 00:00:00 +0000"],
    ["repair-rights.html", "Wed, 11 Nov 2026 00:00:00 +0000"],
    ["repair-demand-letter.html", "Wed, 11 Nov 2026 00:00:00 +0000"],
    ["playstation-access.html", "Wed, 11 Nov 2026 00:00:00 +0000"],
    ["nintendo-access.html", "Wed, 11 Nov 2026 00:00:00 +0000"],
    ["pmd-programmers.html", "Wed, 11 Nov 2026 00:00:00 +0000"],
    ["pmd-repairs.html", "Wed, 11 Nov 2026 00:00:00 +0000"],
    ["pmd-fault-codes-2.html", "Wed, 11 Nov 2026 00:00:00 +0000"],
    ["staying-up.html", "Wed, 11 Nov 2026 00:00:00 +0000"],
    ["pmd-exploded-amylior-alltrack-m3-hd.html", "Sun, 06 Dec 2026 00:00:00 +0000"],
]

ITEM_RE = re.compile(
    r"<item>\s*<title>([^<]*)</title>\s*<link>([^<]*)</link>\s*"
    r"<guid>[^<]*</guid>\s*<description>([^<]*)</description>\s*"
    r"<pubDate>([^<]*)</pubDate>\s*</item>"
)
TITLE_RE = re.compile(r"<title>([^<]*)</title>")
DESC_RE = re.compile(r'<meta name="description" content="([^"]*)">')
SUFFIX_RE = re.compile(
    r"\s+[—-]\s+(PMD\s+)?[—-]\s+BareBoard$|\s+[—-]\s+BareBoard$"
    r"|\s+[—-]\s+Free Hardware Education$"
)

# Minimal entity decoding for the entities the site's titles actually use.
ENTITIES = {
    "&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&apos;": "'",
    "&mdash;": "—", "&ndash;": "–", "&rsquo;": "’", "&lsquo;": "‘",
    "&ldquo;": "“", "&rdquo;": "”", "&hellip;": "…", "&middot;": "·",
}


def decode_entities(text):
    def repl(match):
        ent = match.group(0)
        if ent in ENTITIES:
            return ENTITIES[ent]
        if ent.startswith("&#") and ent.endswith(";"):
            try:
                return chr(int(ent[2:-1].strip("x"), 16) if "x" in ent[2:-1] else int(ent[2:-1]))
            except ValueError:
                return ent
        return ent
    return re.sub(r"&[a-zA-Z#0-9]+;", repl, text)


def escape_xml(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def read_page_meta(rel_path):
    html = (ROOT / rel_path).read_text(encoding="utf-8")
    title_m = TITLE_RE.search(html)
    desc_m = DESC_RE.search(html)
    raw_title = title_m.group(1) if title_m else rel_path
    raw_desc = desc_m.group(1) if desc_m else ""
    title = SUFFIX_RE.sub("", decode_entities(raw_title))
    return title, decode_entities(raw_desc)


def page_url(rel_path):
    if rel_path == "index.html":
        return HOST + "/"
    if rel_path.endswith("/index.html"):
        return HOST + "/" + rel_path[: -len("index.html")]
    return HOST + "/" + rel_path


def link_to_rel(link):
    if not link.startswith(HOST + "/"):
        return None
    rel = link[len(HOST) + 1:]
    return rel if rel else "index.html"


def main():
    check_only = "--check" in sys.argv
    items = {}  # link -> item dict
    if FEED_FILE.exists():
        previous = FEED_FILE.read_text(encoding="utf-8")
        for m in ITEM_RE.finditer(previous):
            items[m.group(2)] = {
                "title": m.group(1), "link": m.group(2),
                "description": m.group(3), "pubDate": m.group(4),
            }
    before = len(items)

    # Refresh title/description from each item's own page (anti-stale).
    for link, item in items.items():
        rel = link_to_rel(link)
        if rel and (ROOT / rel).exists():
            title, desc = read_page_meta(rel)
            item["title"] = escape_xml(title)
            if desc:
                item["description"] = escape_xml(desc)

    # Add listed pages not yet in the feed.
    for rel_path, pub_date in FEED_PAGES:
        link = page_url(rel_path)
        if link in items or not (ROOT / rel_path).exists():
            continue
        title, desc = read_page_meta(rel_path)
        items[link] = {
            "title": escape_xml(title), "link": link,
            "description": escape_xml(desc), "pubDate": pub_date,
        }

    # The Top 100 chart entry: dated from the chart data's own updated
    # field; its description is the page's meta description, which leads
    # with the chart's plain subtitle (brand-consensus open action 4).
    chart_json = ROOT / "hot100-live.json"
    chart_page = ROOT / "hot-100.html"
    if chart_json.exists() and chart_page.exists():
        updated = json.loads(chart_json.read_text(encoding="utf-8"))["updated"]
        day = datetime.strptime(updated, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        pub_date = email.utils.format_datetime(day)
        title, desc = read_page_meta("hot-100.html")
        items[page_url("hot-100.html")] = {
            "title": escape_xml(title), "link": page_url("hot-100.html"),
            "description": escape_xml(desc), "pubDate": pub_date,
        }

    feed_list = sorted(
        items.values(),
        key=lambda it: time.mktime(email.utils.parsedate(it["pubDate"])),
        reverse=True,
    )[:CAP]
    newest = feed_list[0]["pubDate"] if feed_list else "Wed, 11 Nov 2026 00:00:00 +0000"

    def entry(item):
        return (
            "    <item>\n"
            "      <title>" + item["title"] + "</title>\n"
            "      <link>" + item["link"] + "</link>\n"
            "      <guid>" + item["link"] + "</guid>\n"
            "      <description>" + item["description"] + "</description>\n"
            "      <pubDate>" + item["pubDate"] + "</pubDate>\n"
            "    </item>"
        )

    feed_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0">\n'
        "  <channel>\n"
        "    <title>BareBoard — What's New</title>\n"
        "    <link>https://bareboard.org/</link>\n"
        "    <description>Recent additions to BareBoard, the free hardware education resource.</description>\n"
        "    <language>en-us</language>\n"
        "    <lastBuildDate>" + newest + "</lastBuildDate>\n"
        + "\n".join(entry(it) for it in feed_list) + "\n"
        "  </channel>\n"
        "</rss>\n"
    )

    current = FEED_FILE.read_text(encoding="utf-8") if FEED_FILE.exists() else None
    if current == feed_xml:
        print("feed.xml: unchanged")
    elif check_only:
        print("feed.xml: WOULD CHANGE")
    else:
        FEED_FILE.write_text(feed_xml, encoding="utf-8")
        print("feed.xml: written")
    print("  %d items (was %d), newest %s" % (len(feed_list), before, newest))


if __name__ == "__main__":
    main()
