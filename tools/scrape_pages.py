"""Collects reviews and the public offer text from soloha.ua into data/pages.json."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from scrape import get, BASE, ROOT
from bs4 import BeautifulSoup

reviews = []
for page in range(1, 40):
    h = get(f"{BASE}uk/otzivi" + (f"?page={page}" if page > 1 else ""))
    if not h:
        break
    s = BeautifulSoup(h, "lxml")
    items = s.select(".ratings-item")
    if not items:
        break
    for it in items:
        txt = it.select_one(".ratings-item-comment")
        nm = it.select_one(".rating-sender")
        dt = it.select_one(".rating-date")
        stars = [len(r.select(".rate-star-show.star-change")) for r in it.select(".rate-stars")]
        allst = [len(r.select(".rate-star-show")) for r in it.select(".rate-stars")]
        reviews.append({"text": re.sub(r"\s+", " ", txt.get_text(" ", strip=True)) if txt else "",
                        "name": nm.get_text(" ", strip=True) if nm else "", "date": dt.get_text(strip=True) if dt else "",
                        "stars": stars, "of": allst})
    if not s.select_one(f'.pagination a[href$="page={page+1}"]'):
        break
print("reviews", len(reviews))
offer = BeautifulSoup(get(BASE + "uk/dogovor-publichnoj-oferty"), "lxml").select_one("#content")
blocks = []
for el in offer.find_all(["h1", "h2", "h3", "h4", "p", "li"]):
    t = re.sub(r"\s+", " ", el.get_text(" ", strip=True))
    if t and not el.find_parent("li"):
        blocks.append([el.name, t])
json.dump({"reviews": reviews, "offer": blocks}, open(os.path.join(ROOT, "data", "pages.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# ---- category SEO texts (kept for SEO continuity)
from scrape import CATS
seo = {}
for slug, name, subs in CATS:
    for path in [f"uk/{slug}"] + [f"uk/{slug}/{s}" for s, _ in subs]:
        h = get(BASE + path)
        if not h:
            continue
        d = BeautifulSoup(h, "lxml").select_one(".category-description, .cat-description, #category-description, .seo-text, .description")
        if not d:
            continue
        blocks = []
        for el in d.find_all(["h2", "h3", "h4", "p", "li"]):
            t = re.sub(r"\s+", " ", el.get_text(" ", strip=True))
            if t and not (el.name == "p" and el.find_parent("li")):
                blocks.append(["h" if el.name.startswith("h") else el.name, t])
        if blocks:
            seo[path.split("/", 1)[1]] = blocks
data = json.load(open(os.path.join(ROOT, "data", "pages.json"), encoding="utf-8"))
data["seo"] = seo
json.dump(data, open(os.path.join(ROOT, "data", "pages.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("seo texts", {k: len(v) for k, v in seo.items()})
