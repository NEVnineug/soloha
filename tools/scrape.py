"""Collects the catalogue content of the current soloha.ua site into data/catalog.json.

Run once:  python3 tools/scrape.py
Images are downloaded to tools/.cache/img (raw) and processed later by build.py.
"""
import json, os, re, sys, time, hashlib
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, unquote
import requests
from bs4 import BeautifulSoup

BASE = "https://soloha.ua/"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "tools", ".cache")
os.makedirs(os.path.join(CACHE, "html"), exist_ok=True)
os.makedirs(os.path.join(CACHE, "img"), exist_ok=True)
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"
PER_SUB = int(os.environ.get("PER_SUB", "12"))

CATS = [
    ("tkani", "Тканини", [("mebelnye-tkani", "Тканини для меблів"), ("naturalnaya-kozha", "Натуральна шкіра"),
        ("kupony-dlya-podushek", "Купони для подушок"), ("tkani-dlya-ulichnoj-mebeli", "Тканини для вуличних меблів")]),
    ("krovati", "Ліжка", [("dvuspalnye-krovati", "Двоспальні ліжка"), ("odnospalnye-krovati", "Ліжка односпальні"),
        ("krovati-s-podemnym-mehanizmom", "Ліжка з підйомним механізмом"), ("krovati-s-myagkim-izgolovem", "Ліжка з м'яким узголів'ям"),
        ("derevyannye-krovati", "Дерев'яні ліжка"), ("metallicheskie-krovati", "Металеві ліжка"),
        ("dlya-detej-i-podrostkov", "Для дітей та підлітків"), ("dvuhyarusnye-krovati", "Двоярусні ліжка"),
        ("uglovye-krovati", "Кутові ліжка"), ("razdvizhnye-krovati", "Розсувні ліжка"),
        ("krovati-so-vstroennym-matrasom", "Ліжка з вбудованим матрацом"), ("lamelnye-ramki", "Ламельні рамки")]),
    ("matrasy", "Матраци", [("na-bloke-nezavisimyh-pruzhin-pocket-spring", "На блоці незалежних пружин Pocket Spring"),
        ("bespruzhinnye-matrasy", "Безпружинні матраци"), ("sendvich-matrasy-sshitye-s-dvoh-chastej", "Сендвіч-матраци"),
        ("detskie-matrasy", "Дитячі матраци"), ("toppery", "Топпери")]),
    ("myagkaya-mebel", "М'які меблі", [("divany", "Дивани"), ("kresla", "Крісла"), ("mebel-beskarkasnaya", "Безкаркасні меблі")]),
    ("stoly-i-stulya", "Столи та стільці", [("stoly", "Столи"), ("stulya", "Стільці")]),
    ("aksessuary", "Аксесуари", [("ortopedicheskie-podushki", "Ортопедичні подушки"), ("namatrasniki", "Наматрацники"),
        ("postelnoe-belyo", "Постільна білизна"), ("odeyala-i-pledy", "Ковдри та пледи"), ("kovry", "Килими"),
        ("prikrovatnye-tumby", "Приліжкові тумби"), ("komody", "Комоди"), ("pufy-i-lavki", "Пуфи, лавки, етажерки")]),
]


def get(url, tries=4):
    key = hashlib.md5(url.encode()).hexdigest()
    p = os.path.join(CACHE, "html", key + ".html")
    if os.path.exists(p):
        return open(p, encoding="utf-8").read()
    for i in range(tries):
        try:
            r = S.get(url, timeout=40)
            if r.status_code == 200:
                open(p, "w", encoding="utf-8").write(r.text)
                time.sleep(0.15)
                return r.text
            if r.status_code == 404:
                return None
        except Exception as e:
            print("retry", url, e, file=sys.stderr)
        time.sleep(1.5 * (i + 1))
    return None


def fetch_img(src):
    """Download an image from soloha.ua; returns the local cache filename or None."""
    if not src:
        return None
    url = urljoin(BASE, src.replace(" ", "%20"))
    ext = os.path.splitext(unquote(url).split("?")[0])[1].lower() or ".jpg"
    name = hashlib.md5(url.encode()).hexdigest()[:16] + ext
    p = os.path.join(CACHE, "img", name)
    if os.path.exists(p) and os.path.getsize(p) > 0:
        return name
    for i in range(3):
        try:
            r = S.get(url, timeout=60)
            if r.status_code == 200 and (r.content[:4] in (b"RIFF", b"\x89PNG", b"GIF8") or r.content[:2] == b"\xff\xd8"):
                open(p, "wb").write(r.content)
                return name
            if r.status_code in (200, 404):
                return None
        except Exception as e:
            print("img retry", url, e, file=sys.stderr)
        time.sleep(1.5)
    return None


def num(t):
    t = re.sub(r"[^\d.,]", "", t or "").replace(",", ".")
    try:
        return int(float(t))
    except ValueError:
        return None


def parse_cards(html):
    s = BeautifulSoup(html, "lxml")
    out = []
    for pl in s.select("#content .product-layout"):
        a = pl.select_one("h4 a")
        if not a:
            continue
        img = pl.select_one(".image img")
        price_el = pl.select_one("p.price")
        old = price_el.select_one(".price-old") if price_el else None
        new = price_el.select_one(".price-new") if price_el else None
        if new:
            price, old_price = num(new.get_text()), num(old.get_text()) if old else None
        else:
            price, old_price = num(price_el.get_text()) if price_el else None, None
        attrs = []
        for li in pl.select(".product-description__item"):
            n = li.select_one(".product-description__name").get_text(" ", strip=True).rstrip(":")
            v = li.select_one(".product-description__attribute").get_text(" ", strip=True)
            attrs.append([n, v])
        stick = [x.get_text(" ", strip=True) for x in pl.select(".xdstickers")]
        disc = pl.select_one(".stickers, .sticker")
        out.append({
            "url": a["href"], "slug": a["href"].rstrip("/").split("/")[-1], "name": a.get_text(" ", strip=True),
            "img": img.get("src") if img else None, "price": price, "old_price": old_price,
            "stock": (pl.select_one(".product-thumb__stock_status") or BeautifulSoup("", "lxml")).get_text(" ", strip=True),
            "attrs": attrs, "stickers": stick,
        })
    return out


def parse_product(html):
    s = BeautifulSoup(html, "lxml")
    m = s.find(id="product")
    if not m:
        return {}
    d = {}
    code = m.find(string=re.compile("Код товару"))
    if code:
        d["code"] = re.sub(r".*Код товару:\s*", "", code.parent.get_text(" ", strip=True)).split()[0]
    gal = []
    for a in m.select("a.thumbnail, a.thumbnails, .image-additional a, #owl-demo a"):
        h = a.get("href")
        if h and re.search(r"\.(webp|jpe?g|png)$", h, re.I) and h not in gal:
            gal.append(h)
    d["gallery"] = gal[:6]
    d["videos"] = sorted(set(re.findall(r"youtube\.com/(?:embed/|vi/|watch\?v=)([\w-]{11})", str(m))))
    d["benefits"] = [x.get_text(" ", strip=True) for x in m.select(".benefit_description")]
    ms = m.select_one(".manufacturer-stock")
    d["maker_stock"] = ms.get_text(" ", strip=True) if ms else ""
    old = m.select_one(".price-old")
    d["old_price_p"] = num(old.get_text()) if old else None
    opts = []
    for g in s.select("#product-option .form-group"):
        lab = g.select_one("label.control-label")
        if not lab:
            continue
        o = {"label": lab.get_text(" ", strip=True), "values": []}
        for op in g.select("select option"):
            if not op.get("value"):
                continue
            nm = re.sub(r"\s*\([+-]\d+ грн\.\)\s*$", "", re.sub(r"\s+", " ", op.get_text(" ", strip=True))).strip()
            o["values"].append({"name": nm, "delta": int(float(op.get("data-price", "0") or 0)) * (-1 if op.get("data-prefix") == "-" else 1)})
        for inp in g.select("input[type=radio], input[type=checkbox]"):
            lb = inp.find_parent("label")
            nm = lb.select_one(".option-name") if lb else None
            nm = re.sub(r"\s+", " ", (nm or lb).get_text(" ", strip=True)) if lb else ""
            nm = re.sub(r"\s*[+-]\d+ грн\.?\s*$", "", nm).strip()
            im = lb.select_one("img") if lb else None
            o["values"].append({"name": nm, "delta": int(float(inp.get("data-price", "0") or 0)) * (-1 if inp.get("data-prefix") == "-" else 1),
                                "img": im.get("src") if im else None})
        if o["values"]:
            opts.append(o)
    d["options"] = opts
    qd = []
    for row in m.select(".block-discount > div:not(.discount-title)"):
        mm = re.match(r"\s*(\d+)\s+або більше\s+([\d\s]+)", row.get_text(" ", strip=True))
        if mm:
            qd.append([int(mm.group(1)), num(mm.group(2))])
    d["qty_discounts"] = qd
    desc = s.select_one("#description")
    blocks = []
    if desc:
        for el in desc.find_all(["p", "li", "h2", "h3", "h4"]):
            t = re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip()
            if not t or (el.name == "p" and el.find_parent("li")):
                continue
            kind = "li" if el.name == "li" else ("h" if el.name.startswith("h") else "p")
            if kind == "p" and el.find("strong") and len(el.find("strong").get_text(strip=True)) > 3 and t.startswith(el.find("strong").get_text(strip=True)):
                kind = "kv"
            blocks.append([kind, t])
    d["description"] = blocks[:40]
    bc = s.select(".breadcrumb a")
    d["breadcrumb"] = [b.get_text(strip=True) for b in bc][1:-1]
    return d


def main():
    data = {"categories": [], "products": {}}
    order = []

    def add(cards, cat, sub=None):
        for c in cards:
            p = data["products"].setdefault(c["slug"], dict(c, cats=[], subs=[]))
            if cat not in p["cats"]:
                p["cats"].append(cat)
            if sub and sub not in p["subs"]:
                p["subs"].append(sub)
            if c["slug"] not in order:
                order.append(c["slug"])

    for slug, name, subs in CATS:
        html = get(BASE + "uk/" + slug)
        s = BeautifulSoup(html, "lxml")
        last = s.select(".pagination li a")
        pages = max([int(x) for x in re.findall(r"page=(\d+)", " ".join(a.get("href", "") for a in last))] or [1])
        cat = {"slug": slug, "name": name, "pages": pages, "subs": []}
        add(parse_cards(html)[:PER_SUB], slug)
        for sslug, sname in subs:
            sh = get(f"{BASE}uk/{slug}/{sslug}")
            if not sh:
                continue
            ss = BeautifulSoup(sh, "lxml")
            sp = max([int(x) for x in re.findall(r"page=(\d+)", " ".join(a.get("href", "") for a in ss.select('.pagination li a')))] or [1])
            cards = parse_cards(sh)
            cat["subs"].append({"slug": sslug, "name": sname, "pages": sp, "count_page": len(cards)})
            add(cards[:PER_SUB], slug, sslug)
            print(slug, sslug, sp, len(cards))
        data["categories"].append(cat)
    # sale + homepage blocks
    sale = parse_cards(get(BASE + "uk/rasprodazha"))
    add(sale[:24], "sale")
    hs = BeautifulSoup(get(BASE), "lxml")
    data["home"] = {}
    for h3 in hs.select("h3"):
        title = h3.get_text(strip=True)
        box = h3.find_parent(class_=re.compile("box|module|container|featured|latest|special")) or h3.parent
        links = []
        for a in box.select("h4 a"):
            sl = a["href"].rstrip("/").split("/")[-1]
            if sl not in links:
                links.append(sl)
        data["home"][title] = links
    print("home blocks", {k: len(v) for k, v in data["home"].items()})
    # ensure home products are scraped too (they appear on listing pages only sometimes)
    missing = [sl for v in data["home"].values() for sl in v if sl not in data["products"]]
    print("missing home products", len(missing))
    for sl in missing:
        data["products"][sl] = {"url": BASE + "uk/" + sl, "slug": sl, "cats": [], "subs": [], "attrs": [], "stickers": []}

    slugs = list(data["products"].keys())
    print("products", len(slugs))

    def detail(sl):
        p = data["products"][sl]
        h = get(p["url"])
        if not h:
            return
        d = parse_product(h)
        if "name" not in p:
            s = BeautifulSoup(h, "lxml")
            p["name"] = s.find("h1").get_text(" ", strip=True)
            pr = s.select_one("#product .autocalc-product-price, #product .price-new, #product .product-price")
            p["price"] = num(pr.get_text()) if pr else None
            st = s.select_one("#product .manufacturer-stock")
            p["stock"] = ""
            thumb = s.select_one("#product a.thumbnail")
            p["img"] = thumb.get("href") if thumb else None
        p.update(d)
        if not p.get("old_price") and d.get("old_price_p") and d["old_price_p"] != p.get("price"):
            p["old_price"] = d["old_price_p"]

    with ThreadPoolExecutor(4) as ex:
        list(ex.map(detail, slugs))

    # images
    jobs = []
    for p in data["products"].values():
        main_img = p.get("img") or ""
        big = re.sub(r"-\d+x\d+(\.\w+)$", r"-500x500\1", main_img) if main_img else None
        p["img_src"] = big
        jobs.append(big)
        for g in p.get("gallery", [])[1:5]:
            jobs.append(g)
        for o in p.get("options", []):
            for v in o["values"]:
                if v.get("img"):
                    jobs.append(v["img"])
    jobs = [j for j in dict.fromkeys(jobs) if j]
    print("images", len(jobs))
    with ThreadPoolExecutor(5) as ex:
        res = dict(zip(jobs, ex.map(fetch_img, jobs)))
    data["imgmap"] = res
    json.dump(data, open(os.path.join(ROOT, "data", "catalog.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("done")


if __name__ == "__main__":
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    main()
