#!/usr/bin/env python3
"""Build the site-wide Device Explorer data files from the site's own pages.

Reads the site's device content and writes:
  data/device-explorer.json       — domains + devices + assemblies (no rows)
  data/device-explorer-rows.json  — the part rows, keyed by device/assembly

Sources, all the site's own verified material:
  - PMD exploded pages (pmd-exploded-*.html + pmd-q6-edge-3.html):
    28 chairs, component tables keyed by the callout printed on the
    manufacturer's diagram, plus the 325-model census.
  - Device hubs (devices/*/index.html): the Step sections' part tables,
    plus model tables where the hub has one.
  - chip-database.json: 95 chip-to-device entries (evidence: confirmed/likely).
  - datasheets.html: the component index (component + manufacturer +
    description + datasheet link).
  - level-2-controllers/firmware-flash.html: controller parts + datasheets.
  - level-3-systems/autopsy-002-intellivue.html: patient-monitor components.
  - pmd-scooters.html: scooter parts.
  - GPU pages + S7-300 autopsy: listed as guide entries (no parts table
    exists on those pages — never fabricated).

Nothing is invented: every row comes from a table on the source page,
every diagram is the source page's own figure, every document link comes
from the source page or the library index. Where a device has no public
diagram or parts table it is listed with its true coverage (parts / chips /
guide) — never drawn from imagination. Tables that are not component
tables (specifications, fault codes, timelines, full-record tables) are
excluded.

Row format: [pos, part, part2, name, function, qty, link]
  pos    — callout number printed on the manufacturer's diagram, or null
  part   — maker's part number, or null when the table has none
  part2  — second part-number column where the page has one (C300 D365)
  name   — the part's name / maker's description, as printed
  function — the plain-language line from the source page
  qty    — quantity where the table carries one, else null
  link   — a document link from the row's own cells (datasheet, source),
           else null

The builder re-runs cleanly as the site grows: new exploded pages are
picked up by adding one line to CHAIRS, new hubs by one line to HUBS,
and the chip/datasheet harvesters read their files fresh each run.

Usage: python3 tools/build-explorer-data.py [--check]
  --check only reports what would change, and writes nothing.
"""
import html
import json
import os
import re
import sys
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CENSUS = "/home/hatch/workspace/bareboard-pmd-census.json"
TAXONOMY = "/home/hatch/workspace/bareboard-taxonomy.json"

# ---------------------------------------------------------------- PMD chairs
# page -> (device id, display name, census models)
# Fault page follows the chair's controller platform (looked up in the census):
#   Q-Logic -> qlogic page; R-net / VR2 / VSI / Pilot+ / LiNX / FLIGHT -> fault-codes;
#   MK / Shark / DX -> fault-codes-2; unknown -> none.
CHAIRS = [
    ("pmd-exploded-4front-2.html", "4front-2", "Quantum 4Front 2 / 4Front 2 HD",
     ["4Front 2", "4Front 2 HD"]),
    ("pmd-exploded-alltrack-m3.html", "alltrack-m3", "Amylior Alltrack M3",
     ["Alltrack M3"]),
    ("pmd-exploded-amylior-alltrack-m3-hd.html", "alltrack-m3-hd",
     "Amylior Alltrack M3-HD", ["Alltrack M3-HD"]),
    ("pmd-exploded-aviva-fx.html", "aviva-fx", "Invacare Aviva FX",
     ["AVIVA FX"]),
    ("pmd-exploded-c300.html", "c300", "Permobil C300", ["C300"]),
    ("pmd-exploded-f3-corpus.html", "f3-corpus", "Permobil F3 Corpus",
     ["F3 Corpus"]),
    ("pmd-exploded-f5-corpus.html", "f5-corpus", "Permobil F5 Corpus",
     ["F5 Corpus"]),
    ("pmd-exploded-jazzy-1107.html", "jazzy-1107", "Pride Jazzy 1107",
     ["Jazzy 1107"]),
    ("pmd-exploded-jazzy-1450.html", "jazzy-1450", "Pride Jazzy 1450",
     ["Jazzy 1450"]),
    ("pmd-exploded-jazzy-600.html", "jazzy-600", "Pride Jazzy 600",
     ["Jazzy 600"]),
    ("pmd-exploded-jazzy-600-es.html", "jazzy-600-es", "Pride Jazzy 600 ES",
     ["Jazzy 600 ES"]),
    ("pmd-exploded-jazzy-614-hd.html", "jazzy-614-hd", "Pride Jazzy 614 / 614 HD",
     ["Jazzy 614", "Jazzy 614 HD"]),
    ("pmd-exploded-jazzy-623.html", "jazzy-623", "Pride Jazzy 623",
     ["Jazzy 623"]),
    ("pmd-exploded-jazzy-air-2.html", "jazzy-air-2", "Pride Jazzy Air 2",
     ["Jazzy Air 2"]),
    ("pmd-exploded-jazzy-carbon.html", "jazzy-carbon", "Pride Jazzy Carbon",
     ["Jazzy Carbon"]),
    ("pmd-exploded-jazzy-evo-613.html", "jazzy-evo-613", "Pride Jazzy EVO 613",
     ["Jazzy EVO 613", "Jazzy EVO 613 / EVO 613 Li"]),
    ("pmd-exploded-jazzy-evo-614.html", "jazzy-evo-614", "Pride Jazzy EVO 614",
     ["Jazzy EVO 614", "Jazzy EVO 614HD"]),
    ("pmd-exploded-m3-corpus.html", "m3-corpus", "Permobil M3 Corpus",
     ["M3 Corpus"]),
    ("pmd-exploded-m5-corpus.html", "m5-corpus", "Permobil M5 Corpus",
     ["M5 Corpus"]),
    ("pmd-exploded-q500-m.html", "q500-m", "Sunrise Quickie Q500 M",
     ["Q500 M"]),
    ("pmd-exploded-q6-edge-2.html", "q6-edge-2", "Quantum Q6 Edge 2.0",
     ["Q6 Edge 2.0"]),
    ("pmd-exploded-q6-edge-3-stretto.html", "q6-edge-3-stretto",
     "Quantum Q6 Edge 3 Stretto", ["Q6 Edge 3 Stretto"]),
    ("pmd-exploded-q6-edge-4.html", "q6-edge-4", "Quantum Q6 Edge 4",
     ["Q6 Edge 4"]),
    ("pmd-exploded-q6-edge.html", "q6-edge", "Quantum Q6 Edge", ["Q6 Edge"]),
    ("pmd-exploded-q700-m.html", "q700-m", "Sunrise Quickie Q700 M",
     ["Q700 M"]),
    ("pmd-exploded-quickie-pulse-6.html", "quickie-pulse-6",
     "Sunrise Quickie Pulse 6", ["Pulse 6"]),
    ("pmd-exploded-tdx-sp.html", "tdx-sp", "Invacare TDX SP", ["TDX SP"]),
    ("pmd-exploded-tdx-sp2.html", "tdx-sp2", "Invacare TDX SP2", ["TDX SP2"]),
    ("pmd-q6-edge-3.html", "q6-edge-3", "Quantum Q6 Edge 3", ["Q6 Edge 3"]),
]

# ---------------------------------------------------------------- device hubs
# hub dir -> (device id, display name, maker, taxonomy domain)
# Domains verified against ~/workspace/bareboard-taxonomy.json node topics
# on 2026-11-25, except AirPods / GoPro / Pico W / Flipper Zero, which have
# no taxonomy node naming them — mapped by family (noted here, not hidden).
HUBS = [
    ("airpods", "hub-airpods", "Apple AirPods", "Apple", "mobile"),
    ("apple-tv", "hub-apple-tv", "Apple TV", "Apple", "media"),
    ("apple-watch", "hub-apple-watch", "Apple Watch", "Apple", "mobile"),
    ("chromebooks", "hub-chromebooks", "Chromebooks", "Various", "personal-computing"),
    ("cpap", "hub-cpap", "CPAP / BiPAP machines", "Various", "medical"),
    ("dji-drones", "hub-dji-drones", "DJI drones", "DJI", "robotics-drones"),
    ("ebike-controllers", "hub-ebike-controllers", "E-bike controllers", "Various", "transport"),
    ("echo-dot", "hub-echo-dot", "Amazon Echo Dot", "Amazon", "home-consumer"),
    ("esp32", "hub-esp32", "ESP32 family", "Espressif", "components-silicon"),
    ("ev-chargers", "hub-ev-chargers", "EV chargers", "Various", "power-energy"),
    ("flipper-zero", "hub-flipper-zero", "Flipper Zero", "Flipper Devices", "comms-networks"),
    ("gopro", "hub-gopro", "GoPro cameras", "GoPro", "media"),
    ("hearing-aids", "hub-hearing-aids", "Hearing aids", "Various", "medical"),
    ("ipad", "hub-ipad", "Apple iPad", "Apple", "mobile"),
    ("iphone", "hub-iphone", "Apple iPhone", "Apple", "mobile"),
    ("kasa-hs103", "hub-kasa-hs103", "TP-Link Kasa HS103", "TP-Link", "home-consumer"),
    ("mesh-wifi", "hub-mesh-wifi", "Mesh Wi-Fi", "Various", "home-consumer"),
    ("nest-mini", "hub-nest-mini", "Google Nest Mini", "Google", "home-consumer"),
    ("nintendo-switch", "hub-nintendo-switch", "Nintendo Switch", "Nintendo", "gaming"),
    ("pico-w", "hub-pico-w", "Raspberry Pi Pico W", "Raspberry Pi", "components-silicon"),
    ("playstation", "hub-playstation", "Sony PlayStation", "Sony", "gaming"),
    ("raspberry-pi", "hub-raspberry-pi", "Raspberry Pi", "Raspberry Pi", "personal-computing"),
    ("robot-vacuums", "hub-robot-vacuums", "Robot vacuums", "Various", "home-consumer"),
    ("smart-locks", "hub-smart-locks", "Smart locks", "Various", "home-consumer"),
    ("smart-thermostats", "hub-smart-thermostats", "Smart thermostats", "Various", "home-consumer"),
    ("smart-tv", "hub-smart-tv", "Smart TVs", "Various", "media"),
    ("solar-basics", "hub-solar-basics", "Solar basics", "Various", "power-energy"),
    ("sonoff-basic-r3", "hub-sonoff-basic-r3", "Sonoff Basic R3", "Sonoff", "home-consumer"),
    ("ti-84-plus", "hub-ti-84-plus", "TI-84 Plus", "Texas Instruments", "mobile"),
    ("windows-pcs", "hub-windows-pcs", "Windows PCs", "Various", "personal-computing"),
    ("wyze-cam-v3", "hub-wyze-cam-v3", "Wyze Cam v3", "Wyze", "home-consumer"),
    ("xbox", "hub-xbox", "Microsoft Xbox", "Microsoft", "gaming"),
    ("xfinity-xb3", "hub-xfinity-xb3", "Xfinity XB3 / Arris TG1682G", "Arris", "comms-networks"),
    ("e-readers", "hub-e-readers", "E-readers (Kindle & Kobo)", "Various", "mobile"),
]

# Standalone harvested pages: (path, id, name, maker, domain, kind)
# kind "parts" = has a component table; "guide" = page exists, no parts table.
STANDALONE = [
    ("datasheets.html", "datasheet-index", "Datasheet Index", "Various",
     "components-silicon", "parts"),
    ("level-2-controllers/firmware-flash.html", "firmware-flash",
     "Controller firmware flashing", "Various", "foundations", "parts"),
    ("level-3-systems/autopsy-002-intellivue.html", "intellivue",
     "Philips IntelliVue patient monitor", "Philips", "medical", "parts"),
    ("pmd-scooters.html", "scooters", "Mobility scooters", "Various",
     "mobility-pmd", "parts"),
    ("gpu-repair.html", "gpu", "Graphics cards (GPUs)", "Various",
     "components-silicon", "guide"),
    ("autopsy/s7-300-cpu-315-2dp.html", "s7-300",
     "Siemens SIMATIC S7-300 CPU 315-2 DP", "Siemens", "industrial-ag", "guide"),
]

# Taxonomy domains (from ~/workspace/bareboard-taxonomy.json, 20 domains).
DOMAINS = [
    ("foundations", "Foundations & bench craft"),
    ("components-silicon", "Components & silicon"),
    ("mobile", "Mobile devices"),
    ("personal-computing", "Personal computing"),
    ("home-consumer", "Home & consumer"),
    ("media", "Media: audio, video, photography"),
    ("medical", "Medical devices"),
    ("comms-networks", "Communications & networks"),
    ("transport", "Transport"),
    ("power-energy", "Power & energy"),
    ("gaming", "Gaming & entertainment"),
    ("robotics-drones", "Robotics, drones & aerospace"),
    ("mobility-pmd", "Mobility (PMD)"),
    ("industrial-ag", "Industrial & agricultural machinery"),
    ("records-law", "Records, law & preservation"),
    ("software-firmware", "Software & firmware (as repair subjects)"),
    ("materials", "Materials & fabrication"),
    ("standards", "Standards, protocols & certification"),
    ("instruments", "Instruments & test equipment"),
    ("datacenter", "Datacenter & infrastructure"),
]

FAULT_FOR = [
    ("Q-Logic", "/pmd-fault-codes-qlogic.html"),
    ("R-net", "/pmd-fault-codes.html"),
    ("VR2", "/pmd-fault-codes.html"),
    ("VSI", "/pmd-fault-codes.html"),
    ("Pilot+", "/pmd-fault-codes.html"),
    ("LiNX", "/pmd-fault-codes.html"),
    ("FLIGHT", "/pmd-fault-codes.html"),
    ("MK", "/pmd-fault-codes-2.html"),
    ("Shark", "/pmd-fault-codes-2.html"),
    ("DX", "/pmd-fault-codes-2.html"),
]


def clean(text):
    """Strip tags, decode entities, collapse whitespace. Dash-only -> None."""
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    if text in ("", "\u2014", "\u2013", "-", "n/a", "N/A"):
        return None
    return text


def fault_page(controller):
    if not controller:
        return None
    for key, page in FAULT_FOR:
        if key.lower() in controller.lower():
            return page
    return None


class PageParser(HTMLParser):
    """Walk one site page in document order, collecting figures, component
    tables, model tables, and Sources-section links."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.assemblies = []
        self.sources = []
        self.models = []          # {m, chip, notes} from model tables
        self._h2 = None
        self._h3 = None
        self._h3_id = None
        self._in_h2 = False
        self._in_h3 = False
        self._in_sources = False
        self._in_figure = False
        self._in_caption = False
        self._fig = None
        self._pending_figs = []
        self._in_table = False
        self._in_thead = False
        self._headers = []
        self._row = None          # list of (text, link)
        self._cell = None
        self._cell_link = None
        self._in_cell = False
        self._cur_link = None

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == "h2":
            self._in_h2 = True
            self._h2 = ""
        elif tag == "h3":
            self._flush_figures()
            self._in_h3 = True
            self._h3 = ""
            self._h3_id = d.get("id")
        elif tag == "figure":
            self._in_figure = True
            self._fig = {"img": None, "caption": "", "links": []}
        elif tag == "figcaption" and self._in_figure:
            self._in_caption = True
        elif tag == "img" and self._in_figure:
            self._fig["img"] = {
                "src": d.get("src"),
                "srcset": d.get("srcset"),
                "w": d.get("width"),
                "h": d.get("height"),
                "alt": d.get("alt", ""),
            }
        elif tag == "table":
            self._in_table = True
            self._headers = []
            self._table_rows = []
        elif tag == "thead" and self._in_table:
            self._in_thead = True
        elif tag == "tr" and self._in_table:
            self._row = []
        elif tag in ("td", "th") and self._in_table:
            self._in_cell = True
            self._cell = ""
            self._cell_link = None
        elif tag == "a":
            href = d.get("href")
            if href:
                if self._in_sources:
                    self._cur_link = {"href": href, "text": ""}
                elif self._in_caption and self._fig is not None:
                    self._fig["links"].append(href)
                elif self._in_cell and self._cell_link is None:
                    self._cell_link = href
        elif tag in ("footer", "nav"):
            # The footer/nav follow the last section on every page; its
            # links are site chrome, not sources. Never collect them, and
            # never collect the tarpit honeypot link.
            self._in_sources = False

    def handle_data(self, data):
        if self._in_h2:
            self._h2 += data
        elif self._in_h3:
            self._h3 += data
        elif self._in_caption and self._fig is not None:
            self._fig["caption"] += data
        elif self._in_cell:
            self._cell += data
        elif self._cur_link is not None:
            self._cur_link["text"] += data

    def handle_endtag(self, tag):
        if tag == "h2":
            self._in_h2 = False
            t = clean(self._h2 or "")
            self._in_sources = bool(t and "source" in t.lower())
        elif tag == "h3":
            self._in_h3 = False
        elif tag == "figcaption":
            self._in_caption = False
        elif tag == "figure":
            self._in_figure = False
            if self._fig and self._fig.get("img"):
                self._pending_figs.append({
                    "img": self._fig["img"],
                    "caption": clean(self._fig["caption"] or ""),
                    "links": self._fig["links"],
                    "h3": clean(self._h3 or ""),
                    "h3_id": self._h3_id,
                })
            self._fig = None
        elif tag == "thead":
            self._in_thead = False
        elif tag in ("td", "th") and self._in_table:
            self._in_cell = False
            if self._in_thead:
                self._headers.append(clean(self._cell or ""))
            elif self._row is not None:
                self._row.append((clean(self._cell or ""), self._cell_link))
            self._cell = None
            self._cell_link = None
        elif tag == "tr" and self._in_table:
            if self._row is not None and not self._in_thead:
                self._table_rows.append(self._row)
            self._row = None
        elif tag == "table":
            self._in_table = False
            self._finish_table()
        elif tag == "a" and self._cur_link is not None:
            text = clean(self._cur_link["text"] or "")
            href = self._cur_link["href"]
            # Site chrome is not a source: home, about, and the tarpit
            # honeypot link are never document sources.
            if text and href and href not in ("/", "/about.html", "/index.html") \
                    and not href.startswith("/tarpit/"):
                self.sources.append({"t": text, "u": href})
            self._cur_link = None

    def _flush_figures(self):
        for fig in self._pending_figs:
            self.assemblies.append({
                "title": fig["h3"],
                "figs": [fig],
                "rows": [],
                "h3_id": fig.get("h3_id"),
            })
        self._pending_figs = []

    def _finish_table(self):
        rows = self._table_rows
        heads = [h or "" for h in self._headers]
        # Model tables are harvested separately (they describe models,
        # not parts) — but a headerless table has no thead, so heads is
        # empty here; model tables are handled by harvest_models().
        norm = self._classify(heads)
        if norm is None:
            return
        parsed = [self._norm_row(r, norm, heads) for r in rows]
        parsed = [r for r in parsed if r is not None]
        if not parsed:
            return
        figs = self._pending_figs
        self._pending_figs = []
        self.assemblies.append({
            "title": clean(self._h3 or "") or (figs[0]["caption"] if figs else ""),
            "figs": figs,
            "rows": parsed,
            "h3_id": self._h3_id,
        })

    @staticmethod
    def _classify(heads):
        """Return a column kind for component tables, else None."""
        h = [x.lower() for x in heads]
        if not h:
            return None
        joined = " | ".join(h)
        if joined.startswith(("specification", "code", "blinking", "step",
                              "date", "model", "field", "year", "node",
                              "category")):
            return None
        if "callout" in h or "pos" in h:
            return "callout"
        if h[0] == "item" and any("part no" in x for x in h):
            # Newer boilerplate names the callout column "Item"
            # (Jazzy EVO 614): Item | Part No. | Name | Qty | What it does.
            return "callout"
        if h[0].startswith("part"):
            return "parts-list"
        if h[0] == "component":
            return "component"
        return None

    @staticmethod
    def _norm_row(cells, kind, heads):
        """Normalize one table row to
        [pos, part, part2, name, function, qty, link]."""
        texts = [c[0] for c in cells]
        links = [c[1] for c in cells]
        link = next((l for l in links if l), None)

        def get(i):
            return texts[i] if i < len(texts) else None

        if kind == "callout":
            h2 = heads[2].lower() if len(heads) > 2 else ""
            if len(texts) >= 5 and "d365" in h2:
                return [get(0), get(1), get(2), get(3), get(4), None, link]
            if len(texts) >= 5:
                return [get(0), get(1), None, get(2), get(4), get(3), link]
            if len(texts) == 3:
                return [get(0), None, None, get(1), get(2), None, link]
            return None
        if kind == "component":
            # Component | Function  OR  Component | Manufacturer | Description
            # OR other 3-column component tables (e.g. firmware projects:
            # Component | Public firmware / docs | Interface).
            if len(texts) >= 3:
                if heads[1].lower() == "manufacturer":
                    fn = get(2)
                    if get(1):
                        fn = (get(1) + " \u2014 " + fn) if fn else get(1)
                    return [None, None, None, get(0), fn, None, links[0]]
                fn = get(1)
                if get(2) and len(heads) > 2:
                    fn = (fn + f" ({heads[2]}: {get(2)})") if fn else get(2)
                return [None, None, None, get(0), fn, None, links[0]]
            if len(texts) == 2:
                return [None, None, None, get(0), get(1), None, links[0]]
            return None
        # parts-list shapes:
        #  Part | What this part does
        #  Part (maker's name) | Maker's part no. | What it is
        #  Part | Vendor | Size | Interface | Datasheet
        h = [x.lower() for x in heads]
        if "datasheet" in h and "vendor" in h:
            fn = ". ".join(x for x in [get(1), get(2), get(3)] if x)
            return [None, get(0), None, get(0), fn or None, None, links[4]]
        if len(texts) == 3 and "part no" in (h[1] if len(h) > 1 else ""):
            return [None, get(1), None, get(0), get(2), None, link]
        if len(texts) >= 2:
            return [None, None, None, get(0), get(1), None, link]
        return None


def harvest_models(path):
    """Model tables: first header cell contains 'model'. Returns
    [{m, chip, notes}] — informational, not parts."""
    text = open(path, encoding="utf-8", errors="replace").read()
    out = []
    for tb in re.findall(r"<table.*?</table>", text, re.S):
        first = re.search(r"<tr>\s*<th[^>]*>(.*?)</th>", tb, re.S)
        if not first:
            continue
        heads = [clean(x) or "" for x in
                 re.findall(r"<th[^>]*>(.*?)</th>", tb, re.S)]
        if not heads or "model" not in heads[0].lower():
            continue
        chip_i = next((i for i, h in enumerate(heads)
                       if "chip" in h.lower() or h.lower() in ("soc", "cpu")), None)
        for tr in re.findall(r"<tr><td.*?</tr>", tb, re.S):
            cells = [clean(x) for x in
                     re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
            if not cells or not cells[0]:
                continue
            notes = " \u2014 ".join(c for i, c in enumerate(cells)
                                    if i != 0 and i != chip_i and c)
            out.append({
                "m": cells[0],
                "chip": cells[chip_i] if chip_i is not None and chip_i < len(cells) else None,
                "notes": notes or None,
            })
    return out


def norm_name(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def build():
    census = json.load(open(CENSUS))
    by_model = {m["model"]: m for m in census}
    chips_db = json.load(open(os.path.join(ROOT, "chip-database.json")))
    devices = []
    rows_out = {}
    total_rows = 0
    total_figs = 0

    def add_device(dev, assemblies, row_map):
        nonlocal total_rows, total_figs
        dev["assemblies"] = assemblies
        devices.append(dev)
        rows_out[dev["id"]] = row_map
        total_rows += sum(len(r) for r in row_map.values())
        total_figs += sum(len(a["figs"]) for a in assemblies)

    def parse_page(path):
        parser = PageParser()
        parser.feed(open(path, encoding="utf-8", errors="replace").read())
        parser._flush_figures()
        return parser

    def assemblies_from(parser):
        assemblies, row_map = [], {}
        for i, a in enumerate(parser.assemblies):
            aid = f"a{i+1:02d}"
            figs = []
            for f in a["figs"]:
                img = f["img"]
                m = re.search(r"Fig\.\s*\d+", f["caption"] or "")
                figs.append({
                    "src": img["src"],
                    "srcset": img.get("srcset"),
                    "w": int(img["w"]) if img.get("w") else None,
                    "h": int(img["h"]) if img.get("h") else None,
                    "fig": m.group(0) if m else None,
                })
            assemblies.append({
                "id": aid,
                "title": a["title"],
                "figs": figs,
                "rows": len(a["rows"]),
                "anchor": a.get("h3_id"),
            })
            row_map[aid] = a["rows"]
        return assemblies, row_map

    # ---- PMD chairs ----
    for page, cid, name, models in CHAIRS:
        path = os.path.join(ROOT, page)
        if not os.path.exists(path):
            print(f"WARN missing page {page}")
            continue
        parser = parse_page(path)
        found = [by_model[m] for m in models if m in by_model]
        maker = found[0]["maker"] if found else None
        controller = found[0]["controller_platform"] if found else None
        coverage = found[0]["coverage"]["exploded_view"] if found else "unknown"
        rank = {"full": 3, "partial": 2, "manual-only": 1, "none": 0}
        for m in found:
            cov = m["coverage"]["exploded_view"]
            if rank.get(cov, 0) > rank.get(coverage, 0):
                coverage = cov
        fda = [m["fda_510k"] for m in found if m.get("fda_510k")]
        assemblies, row_map = assemblies_from(parser)
        add_device({
            "id": cid, "kind": "chair", "name": name, "maker": maker,
            "domain": "mobility-pmd", "coverage": coverage,
            "controller": controller, "page": "/" + page,
            "fault": fault_page(controller),
            "sources": parser.sources, "models": [],
            "fda_510k": fda,
        }, assemblies, row_map)

    # ---- device hubs ----
    for hub, hid, name, maker, domain in HUBS:
        path = os.path.join(ROOT, "devices", hub, "index.html")
        if not os.path.exists(path):
            print(f"WARN missing hub {hub}")
            continue
        parser = parse_page(path)
        assemblies, row_map = assemblies_from(parser)
        has_parts = sum(len(r) for r in row_map.values()) > 0
        add_device({
            "id": hid, "kind": "hub", "name": name, "maker": maker,
            "domain": domain, "coverage": "parts" if has_parts else "guide",
            "controller": None, "page": f"/devices/{hub}/",
            "fault": None, "sources": parser.sources,
            "models": harvest_models(path), "fda_510k": [],
        }, assemblies, row_map)

    # ---- standalone pages ----
    for page, sid, name, maker, domain, kind in STANDALONE:
        path = os.path.join(ROOT, page)
        if not os.path.exists(path):
            print(f"WARN missing page {page}")
            continue
        parser = parse_page(path)
        assemblies, row_map = assemblies_from(parser)
        if kind == "guide":
            assemblies, row_map = [], {}
        add_device({
            "id": sid, "kind": "collection" if sid == "datasheet-index" else "device",
            "name": name, "maker": maker, "domain": domain,
            "coverage": "parts" if row_map else "guide",
            "controller": None, "page": "/" + page,
            "fault": None, "sources": parser.sources,
            "models": [], "fda_510k": [],
        }, assemblies, row_map)

    # ---- chips: attach to hub devices, or make chip-only devices ----
    by_id = {d["id"]: d for d in devices}
    hub_keys = {hid: norm_name(hub) for hub, hid, _, _, _ in HUBS}
    chip_rows = {}   # device id -> [rows]
    unmatched = []
    for e in chips_db["entries"]:
        target = None
        dn = norm_name(e["device"])
        for hid, key in hub_keys.items():
            if key and key in dn:
                target = hid
                break
        if target is None:
            unmatched.append(e)
            continue
        fn = e["function"]
        if e.get("evidence"):
            fn = f"{fn} \u2014 evidence: {e['evidence']}"
        chip_rows.setdefault(target, []).append(
            [None, e["chip"], None, e["chip"], fn, None, None])
    for did, crows in chip_rows.items():
        dev = by_id[did]
        aid = f"a{len(dev['assemblies']) + 1:02d}"
        dev["assemblies"].append({
            "id": aid, "title": "Key chips", "figs": [], "rows": len(crows),
            "anchor": None,
        })
        rows_out[did][aid] = crows
        total_rows += len(crows)
        if dev["coverage"] == "guide":
            dev["coverage"] = "chips"
    # chip-only devices (no hub page on the site)
    seen = set()
    for e in unmatched:
        if e["device"] in seen:
            continue
        seen.add(e["device"])
        same = [x for x in unmatched if x["device"] == e["device"]]
        crows = []
        for x in same:
            fn = x["function"]
            if x.get("evidence"):
                fn = f"{fn} \u2014 evidence: {x['evidence']}"
            crows.append([None, x["chip"], None, x["chip"], fn, None, None])
        domain = "mobile"
        dl = e["device"].lower()
        if "tesla" in dl:
            domain = "transport"
        elif "starlink" in dl:
            domain = "comms-networks"
        elif "ring" in dl or "echo" in dl or "dash wand" in dl:
            domain = "home-consumer"
        cid = "chip-" + re.sub(r"[^a-z0-9]+", "-", e["device"].lower()).strip("-")
        add_device({
            "id": cid, "kind": "chips", "name": e["device"],
            "maker": e.get("device_manufacturer"), "domain": domain,
            "coverage": "chips", "controller": None, "page": "/chips.html",
            "fault": None, "sources": [], "models": [], "fda_510k": [],
        }, [{"id": "a01", "title": "Key chips", "figs": [],
             "rows": len(crows), "anchor": None}],
            {"a01": crows})

    # ---- global model list: PMD census + hub models ----
    chair_by_model = {}
    for page, cid, name, models in CHAIRS:
        for m in models:
            chair_by_model[m] = cid
    models_out = [{
        "maker": m["maker"],
        "model": m["model"],
        "coverage": m["coverage"]["exploded_view"],
        "controller": m["controller_platform"],
        "device": chair_by_model.get(m["model"]),
    } for m in census]
    for d in devices:
        for mo in d.get("models", []):
            models_out.append({
                "maker": d["maker"],
                "model": mo["m"],
                "coverage": d["coverage"],
                "controller": None,
                "device": d["id"],
                "chip": mo.get("chip"),
            })

    domains_out = [{"id": did, "name": name,
                    "devices": [d["id"] for d in devices if d["domain"] == did]}
                   for did, name in DOMAINS]
    index = {
        "generated": "2026-11-25",
        "version": 2,
        "domains": domains_out,
        "devices": devices,
        "models": models_out,
    }
    return index, rows_out, total_rows, total_figs, len(unmatched)


def main():
    check_only = "--check" in sys.argv
    index, rows_out, total_rows, total_figs, n_unmatched = build()
    idx_path = os.path.join(ROOT, "data", "device-explorer.json")
    rows_path = os.path.join(ROOT, "data", "device-explorer-rows.json")
    idx_text = json.dumps(index, ensure_ascii=False, separators=(",", ":")) + "\n"
    rows_text = json.dumps(rows_out, ensure_ascii=False, separators=(",", ":")) + "\n"
    n_dev = len(index["devices"])
    n_asm = sum(len(d["assemblies"]) for d in index["devices"])
    n_models = len(index["models"])
    print(f"devices: {n_dev}  assemblies: {n_asm}  figures: {total_figs}  rows: {total_rows}  models: {n_models}")
    print(f"index bytes: {len(idx_text)}  rows bytes: {len(rows_text)}")
    from collections import Counter
    print("by domain:", dict(Counter(d["domain"] for d in index["devices"])))
    print("by coverage:", dict(Counter(d["coverage"] for d in index["devices"])))
    print("by kind:", dict(Counter(d["kind"] for d in index["devices"])))
    for d in index["devices"]:
        r = sum(a["rows"] for a in d["assemblies"])
        print(f"  {d['id']:28} {d['domain']:18} {d['coverage']:11} asm={len(d['assemblies']):3} rows={r:5} models={len(d.get('models', []))}")
    if check_only:
        for path, text in ((idx_path, idx_text), (rows_path, rows_text)):
            old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
            print(("UNCHANGED " if old == text else "WOULD CHANGE ") + path)
        return
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    open(idx_path, "w", encoding="utf-8").write(idx_text)
    open(rows_path, "w", encoding="utf-8").write(rows_text)
    print("wrote " + idx_path)
    print("wrote " + rows_path)


if __name__ == "__main__":
    main()
