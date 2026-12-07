"""Static site generator for the redesigned soloha.ua.

    python3 tools/build.py          -> writes the site into ./docs

Content sources:
  data/catalog.json  - catalogue scraped from the current site (tools/scrape.py)
  data/pages.json    - reviews + public offer (tools/scrape_pages.py)
  data/site.json     - contacts, navigation, hand-edited copy
"""
import hashlib, json, math, os, re, shutil, sys
from datetime import date
from jinja2 import Environment, FileSystemLoader
from markupsafe import Markup, escape
from PIL import Image, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
OUT = os.path.join(ROOT, "docs")
CACHE = os.path.join(ROOT, "tools", ".cache")
IMG_CACHE = os.path.join(CACHE, "img")
ASSETS = os.path.join(ROOT, "src", "assets")

SITE = json.load(open(os.path.join(ROOT, "data", "site.json"), encoding="utf-8"))
CAT = json.load(open(os.path.join(ROOT, "data", "catalog.json"), encoding="utf-8"))
PAGES = json.load(open(os.path.join(ROOT, "data", "pages.json"), encoding="utf-8"))
BASE_URL = SITE["base_url"].rstrip("/") + "/"

# --------------------------------------------------------------------------- images
_done = set()


def _save_webp(im, path, q=78):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if im.mode not in ("RGB", "RGBA"):
        im = im.convert("RGB")
    im.save(path, "WEBP", quality=q, method=6)


def product_img(cache_name, size=None):
    """Re-encodes a downloaded product image into docs/img/p and returns its site path."""
    if not cache_name:
        return None
    base = os.path.splitext(cache_name)[0] + (f"-{size}" if size else "")
    rel = f"img/p/{base}.webp"
    dst = os.path.join(OUT, rel)
    if rel not in _done and not os.path.exists(dst):
        try:
            im = Image.open(os.path.join(IMG_CACHE, cache_name))
            im = ImageOps.exif_transpose(im)
            if im.mode in ("P", "LA"):
                im = im.convert("RGBA")
            if im.mode == "RGBA":
                bg = Image.new("RGB", im.size, (255, 255, 255))
                bg.paste(im, mask=im.split()[-1])
                im = bg
            if size:
                im.thumbnail((size, size), Image.LANCZOS)
            _save_webp(im, dst, 80)
        except Exception as e:  # broken download
            print("img fail", cache_name, e, file=sys.stderr)
            return None
    _done.add(rel)
    return rel


def asset_img(name, widths=(640, 1200, 1800), crop=None, q=76):
    """Marketing image -> responsive webp set. crop=(ratio_w, ratio_h) centre-crops."""
    src = os.path.join(ASSETS, name)
    im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    if crop:
        rw, rh = crop
        w, h = im.size
        if w / h > rw / rh:
            nw = int(h * rw / rh)
            im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
        else:
            nh = int(w * rh / rw)
            im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
    stem = os.path.splitext(name)[0] + (f"-c{crop[0]}x{crop[1]}" if crop else "")
    out, ws = [], [w for w in widths if w < im.size[0]] + [min(im.size[0], max(widths))]
    ws = sorted(set(ws))
    for w in ws:
        rel = f"img/m/{stem}-{w}.webp"
        dst = os.path.join(OUT, rel)
        if not os.path.exists(dst):
            t = im.copy()
            if t.size[0] > w:
                t = t.resize((w, round(t.size[1] * w / t.size[0])), Image.LANCZOS)
            _save_webp(t, dst, q)
        out.append((rel, w))
    return {"src": out[-1][0] if len(out) < 2 else out[min(1, len(out) - 1)][0], "srcset": out,
            "w": ws[-1], "h": round(im.size[1] * ws[-1] / im.size[0])}


# --------------------------------------------------------------------------- catalogue model
STOCK_IN = ("Є в наявності",)


def attr(p, name):
    for n, v in p.get("attrs", []):
        if n == name:
            return v
    return None


def clean_brand(b):
    return re.sub(r"\s*\(.*?\)\s*", "", b or "").strip() or b


def money(v):
    if v is None:
        return ""
    return f"{int(v):,}".replace(",", " ") + " грн"


def stock_info(p):
    s = (p.get("stock") or "").strip()
    if not s:
        ms = p.get("maker_stock", "")
        s = "Є в наявності" if "На складі" in ms else ""
    if s in STOCK_IN:
        return s, "in"
    if s.startswith("На складі"):
        return s, "in"
    return s, "order" if s else ""


def short_specs(p):
    c = p.get("cats", [])
    out = []
    if attr(p, "Ширина спального місця"):
        out.append(f"Спальне місце {attr(p,'Ширина спального місця').replace(' см','')}×{attr(p,'Довжина спального місця').replace(' см.','').replace(' см','')} см")
    elif attr(p, "Рівень жорсткості"):
        out.append(attr(p, "Рівень жорсткості").capitalize())
        if attr(p, "Висота матраца"):
            out.append("висота " + attr(p, "Висота матраца"))
    elif attr(p, "Тип тканини"):
        out.append(attr(p, "Тип тканини"))
        if attr(p, "Зносостійкість"):
            out.append(attr(p, "Зносостійкість"))
    elif attr(p, "Механізм трансформації"):
        out.append(attr(p, "Механізм трансформації"))
    if attr(p, "Габарити (ШхДхВ)") and not out:
        out.append(attr(p, "Габарити (ШхДхВ)"))
    return " · ".join(out)


CAT_BY_SLUG = {c["slug"]: c for c in CAT["categories"]}
SUB_INDEX = {}
for c in CAT["categories"]:
    for s in c["subs"]:
        SUB_INDEX[(c["slug"], s["slug"])] = s


def group_blocks(blocks):
    out = []
    for kind, t in blocks or []:
        if kind == "li":
            if out and out[-1][0] == "ul":
                out[-1][1].append(t)
            else:
                out.append(["ul", [t]])
        else:
            out.append([kind, t])
    return out


FACET_DEFS = {
    "krovati": [("width", "Ширина спального місця"), ("frame", "Матеріал каркасу")],
    "matrasy": [("hard", "Рівень жорсткості"), ("width", "Ширина матраца")],
    "tkani": [("ftype", "Тип тканини")],
    "myagkaya-mebel": [("mech", "Механізм трансформації")],
}


def width_key(v):
    m = re.match(r"(\d+)", v or "")
    return (int(m.group(1)) if m else 9999, "(" in (v or ""))


def facets(items, cat_slug):
    from collections import Counter
    f = {"showroom": sum(1 for p in items if p["showroom"]), "instock": sum(1 for p in items if p["sclass"] == "in"),
         "sale": sum(1 for p in items if p["discount"]),
         "pmin": min((p["price"] for p in items), default=0), "pmax": max((p["price"] for p in items), default=0), "groups": []}
    for key, title in FACET_DEFS.get(cat_slug, []):
        c = Counter(p["filters"][key] for p in items if p["filters"].get(key))
        if len(c) > 1:
            vals = sorted(c.items(), key=lambda kv: width_key(kv[0]) if key == "width" else -kv[1])
            f["groups"].append({"key": key, "title": title, "values": vals})
    b = Counter(p["brand"] for p in items if p["brand"])
    if len(b) > 1:
        f["groups"].append({"key": "brand", "title": "Виробник", "values": sorted(b.items(), key=lambda kv: kv[0].lower())})
    return f


def build_products():
    prods = {}
    homes_new = set(CAT["home"].get("Нові надходження", []))
    for slug, p in CAT["products"].items():
        if not p.get("name") or not p.get("price"):
            continue
        cats = [c for c in p.get("cats", []) if c in CAT_BY_SLUG]
        if not cats:  # products only from the homepage blocks / sale -> infer by breadcrumb
            bc = p.get("breadcrumb") or []
            for c in CAT["categories"]:
                if bc and (bc[0] == c["name"] or bc[0].lower().startswith(c["name"].lower()[:5])):
                    cats = [c["slug"]]
            if not cats:
                n = p["name"].lower()
                cats = ["matrasy"] if ("матрац" in n or "топпер" in n) else ["tkani"] if ("велюр" in n or "тканин" in n) else ["aksessuary"]
            p["cats"] = cats
        main = product_img(CAT["imgmap"].get(p.get("img_src")))
        if not main:
            continue
        gal = [main]
        for g in p.get("gallery", [])[1:5]:
            r = product_img(CAT["imgmap"].get(g))
            if r and r not in gal:
                gal.append(r)
        opts = []
        for o in p.get("options", []):
            vals = []
            for v in o["values"]:
                vv = dict(v)
                if v.get("img"):
                    vv["img"] = product_img(CAT["imgmap"].get(v["img"]))
                vals.append(vv)
            opts.append({"label": re.sub(r"\s+", " ", o["label"]).strip(), "values": vals,
                         "radio": any(v.get("img") for v in vals) and len(vals) <= 8})
        stock, sclass = stock_info(p)
        price, old = p["price"], p.get("old_price")
        if old and old <= price:
            old = None
        is_fabric = cats[0] == "tkani"
        brand = clean_brand(attr(p, "Виробник") or re.sub(r"^Виробник:\s*|\s*Наявність:.*$", "", p.get("maker_stock", "")))
        prods[slug] = {
            "slug": slug, "name": p["name"], "url": "uk/" + re.sub(r"^product&product_id=(\d+)$", r"product-\1", slug) + "/", "price": price, "old": old,
            "discount": round((1 - price / old) * 100) if old else 0,
            "img": main, "gallery": gal, "stock": stock, "sclass": sclass,
            "showroom": "Є в шоурумі" in p.get("stickers", []) or "Товар є на виставці" in p.get("benefits", []),
            "new": slug in homes_new, "cat": cats[0], "cats": cats, "subs": p.get("subs", []),
            "brand": brand, "attrs": [a for a in p.get("attrs", []) if a[0] != "Виробник"],
            "specs": short_specs(p), "code": p.get("code", ""), "videos": p.get("videos", [])[:4],
            "benefits": [b for b in p.get("benefits", []) if b not in ("Є відео товару",)],
            "options": opts, "description": group_blocks(p.get("description", [])), "is_fabric": is_fabric,
            "qty": p.get("qty_discounts", []),
            "parts": None if is_fabric or price < 1500 else math.ceil(price / 5),
            "filters": {
                "width": attr(p, "Ширина спального місця") or attr(p, "Ширина матраца"),
                "hard": attr(p, "Рівень жорсткості"),
                "ftype": attr(p, "Тип тканини"),
                "frame": attr(p, "Матеріал каркасу"),
                "mech": attr(p, "Механізм трансформації"),
            },
        }
    return prods


# --------------------------------------------------------------------------- rendering
env = Environment(loader=FileSystemLoader(os.path.join(SRC, "templates")), autoescape=True,
                  trim_blocks=True, lstrip_blocks=True)
env.filters["money"] = money
env.filters["num"] = lambda v: f"{int(v):,}".replace(",", " ")
env.filters["brand"] = clean_brand
env.filters["initial"] = lambda s: (s or "?").strip()[:1].upper()


def plural(n, one, few, many):
    n = abs(int(n))
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


env.filters["plural"] = lambda n, a, b, c: plural(n, a, b, c)
env.globals["icons"] = Markup(open(os.path.join(SRC, "templates", "_icons.svg"), encoding="utf-8").read())
env.globals["SITE"] = SITE
env.globals["year"] = date.today().year


def icon(name, cls=""):
    return Markup(f'<svg class="i {cls}" aria-hidden="true"><use href="#i-{name}"/></svg>')


env.globals["icon"] = icon

SITEMAP = []


def render(tpl, path, **ctx):
    """path like 'uk/dostavka/' or '' (home) or '404.html'."""
    depth = 0 if path in ("", "404.html") else path.strip("/").count("/") + 1
    root = "../" * depth if depth else "./"
    ctx.setdefault("canonical", BASE_URL + path if path != "404.html" else None)

    def u(p=""):
        if p.startswith(("http", "tel:", "mailto:", "viber:", "#", "javascript")):
            return p
        return (root + p) if p else root

    ctx["u"] = u
    ctx["root"] = root
    ctx["path"] = path
    html = env.get_template(tpl).render(**ctx)
    html = re.sub(r"\n\s*\n+", "\n", html)
    dst = os.path.join(OUT, path, "index.html") if not path.endswith(".html") else os.path.join(OUT, path)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    open(dst, "w", encoding="utf-8").write(html)
    if path != "404.html" and not ctx.get("noindex"):
        SITEMAP.append((path, ctx.get("priority", "0.6")))


def src_img_attrs(img, sizes="100vw"):
    srcset = ", ".join(f"{r} {w}w" for r, w in img["srcset"])
    return img, srcset, sizes


def main():
    if os.path.exists(OUT):
        for item in os.listdir(OUT):
            if item in ("img",):
                continue
            p = os.path.join(OUT, item)
            shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
    os.makedirs(OUT, exist_ok=True)
    for d in ("css", "js", "fonts", "img"):
        s = os.path.join(SRC, d)
        if os.path.isdir(s):
            shutil.copytree(s, os.path.join(OUT, d), dirs_exist_ok=True)
    for f in ("api",):
        s = os.path.join(ROOT, f)
        if os.path.isdir(s):
            shutil.copytree(s, os.path.join(OUT, f), dirs_exist_ok=True)

    P = build_products()
    print("products", len(P))

    # marketing images
    M = {
        "hero_main": asset_img("reasons.jpg", (560, 850), crop=(4, 5)),
        "hero_a": asset_img("showroom-44.jpg", (480, 800), crop=(1, 1)),
        "hero_b": asset_img("showroom-22.jpg", (480, 800), crop=(1, 1)),
        "reasons": asset_img("showroom-33.jpg", (640, 1000), crop=(4, 5)),
        "cta": asset_img("showroom-66.jpg", (900, 1280)),
        "showroom": [asset_img(f"showroom-{n}.jpg", (480, 960, 1280)) for n in ("55", "44", "22", "33", "66", "1")],
        "fabric_swatches": [asset_img(f"fabric-{n:02d}.jpg", (360, 600), crop=(3, 4)) for n in range(13)],
    }
    tiles = {
        "krovati": asset_img("showroom-44.jpg", (640, 1000, 1280), crop=(7, 6)),
        "matrasy": asset_img("cat-matrasi.jpg", (480,)),
        "myagkaya-mebel": asset_img("showroom-22.jpg", (640, 1000), crop=(16, 10)),
        "tkani": asset_img("cat-tkani.jpg", (380,)),
        "stoly-i-stulya": asset_img("cat-stoly-i-stulya2.jpg", (480, 720)),
        "aksessuary": asset_img("cat-komod.jpg", (559,)),
    }
    M["tiles"] = tiles

    # category meta
    cats = []
    for c in CAT["categories"]:
        total = max((c["pages"] - 1) * 15, len([p for p in P.values() if c["slug"] in p["cats"]]))
        subs = []
        for s in c["subs"]:
            sc = [p for p in P.values() if s["slug"] in p["subs"] and c["slug"] in p["cats"]]
            approx = (s["pages"] - 1) * 15 if s["pages"] > 1 else s["count_page"]
            subs.append(dict(s, url=f"uk/{c['slug']}/{s['slug']}/", approx=approx, shown=len(sc)))
        cats.append(dict(c, url=f"uk/{c['slug']}/", total=total, subs=subs, **SITE["categories"].get(c["slug"], {})))
    env.globals["CATS"] = cats
    env.globals["M"] = M

    # emoji were lost on the source site and show up as runs of "?": drop those runs
    for r in PAGES["reviews"]:
        r["text"] = re.sub(r"\s*\?{2,}", "", r["text"] or "").strip()
    reviews = [r for r in PAGES["reviews"] if r["text"] and len(r["text"]) > 40]
    rated = [sum(r["stars"]) / len(r["stars"]) for r in PAGES["reviews"] if r["stars"] and all(r["stars"])]
    rstats = {"count": len(PAGES["reviews"]), "avg": round(sum(rated) / len(rated), 1) if rated else None, "rated": len(rated)}
    env.globals["RSTATS"] = rstats
    featured_reviews = [r for r in reviews if 160 < len(r["text"]) < 560 and r["date"].endswith(("2026", "2025"))
                        and r["stars"] and min(r["stars"]) == 5][:9]

    # ---------------- search index
    os.makedirs(os.path.join(OUT, "data"), exist_ok=True)
    idx = [{"n": p["name"], "u": p["url"], "i": p["img"], "p": p["price"], "o": p["old"], "c": CAT_BY_SLUG[p["cat"]]["name"],
            "b": p["brand"]} for p in P.values()]
    json.dump(idx, open(os.path.join(OUT, "data", "search.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

    # ---------------- pages
    # only items with a real old price; the original home block also lists items without one
    home_sale = [P[s] for s in CAT["home"].get("Товари зі знижкою", []) if s in P and P[s]["discount"]]
    seen_cats = {}
    for p in sorted(P.values(), key=lambda p: -p["discount"]):
        if len(home_sale) >= 12 or not p["discount"]: break
        if p in home_sale or seen_cats.get((p["subs"][0] if p["subs"] else p["cat"]), 0) >= 2: continue
        seen_cats[(p["subs"][0] if p["subs"] else p["cat"])] = seen_cats.get((p["subs"][0] if p["subs"] else p["cat"]), 0) + 1
        home_sale.append(p)
    home_new = [P[s] for s in CAT["home"].get("Нові надходження", []) if s in P]
    showroom_picks = [p for p in P.values() if p["showroom"] and p["cat"] in ("krovati", "myagkaya-mebel", "matrasy")][:10]
    render("home.html", "", title=SITE["seo"]["home_title"], description=SITE["seo"]["home_description"],
           home_sale=home_sale, home_new=home_new, showroom_picks=showroom_picks, reviews=featured_reviews[:6], priority="1.0",
           page_type="home")

    for c in cats:
        items = [p for p in P.values() if c["slug"] in p["cats"]]
        items.sort(key=lambda p: (not p["showroom"], p["sclass"] != "in", -p["discount"]))
        render("category.html", c["url"], cat=c, sub=None, items=items, facets=facets(items, c["slug"]),
               seo_blocks=group_blocks(PAGES.get("seo", {}).get(c["slug"])),
               title=c.get("seo_title") or f"{c['name']} — купити в Києві з доставкою по Україні | SOLOHA",
               description=c.get("seo_description", ""), priority="0.9",
               crumbs=[("Каталог", None), (c["name"], None)])
        for s in c["subs"]:
            sitems = [p for p in P.values() if s["slug"] in p["subs"] and c["slug"] in p["cats"]]
            render("category.html", s["url"], cat=c, sub=s, items=sitems, facets=facets(sitems, c["slug"]),
                   seo_blocks=group_blocks(PAGES.get("seo", {}).get(c["slug"] + "/" + s["slug"])),
                   title=f"{s['name']} — купити в Києві, ціни | SOLOHA",
                   description=f"{s['name']} в магазині SOLOHA: фото, ціни, наявність у шоурумі в Києві. Допоможемо підібрати без переплат. Доставка по Україні, оплата частинами.",
                   priority="0.8", crumbs=[(c["name"], c["url"]), (s["name"], None)])

    sale_items = [p for p in P.values() if "sale" in CAT["products"][p["slug"]].get("cats", []) or p["discount"]]
    sale_items.sort(key=lambda p: -p["discount"])
    render("category.html", "uk/rasprodazha/", cat={"slug": "rasprodazha", "name": "Розпродаж", "url": "uk/rasprodazha/", "subs": [],
           "intro": "Товари зі знижкою та розпродаж з виставки шоуруму. Кількість обмежена — уточнюйте наявність у менеджера.", "total": len(sale_items)},
           sub=None, items=sale_items, facets=facets(sale_items, "sale"), seo_blocks=None, title="Розпродаж меблів, матраців і тканин зі знижкою | SOLOHA",
           description="Розпродаж і товари зі знижкою в SOLOHA: матраци, ліжка, тканини, подушки. Шоурум у Києві, доставка по Україні.",
           crumbs=[("Розпродаж", None)], priority="0.8")

    for p in P.values():
        c = CAT_BY_SLUG[p["cat"]]
        sub = next((s for s in cats if s["slug"] == p["cat"]), None)
        subo = None
        if p["subs"]:
            subo = next((s for s in next(x for x in cats if x["slug"] == p["cat"])["subs"] if s["slug"] == p["subs"][0]), None)
        related = [q for q in P.values() if q["slug"] != p["slug"] and (set(q["subs"]) & set(p["subs"]) or q["cat"] == p["cat"])]
        related.sort(key=lambda q: (not (set(q["subs"]) & set(p["subs"])), abs(q["price"] - p["price"])))
        crumbs = [(c["name"], f"uk/{c['slug']}/")]
        if subo:
            crumbs.append((subo["name"], subo["url"]))
        crumbs.append((p["name"], None))
        desc = f"{p['name']} — {money(p['price'])}. " + ("Є в шоурумі в Києві. " if p["showroom"] else "") + \
               ("Оплата частинами без переплат. " if p["parts"] else "") + "Консультація та підбір, доставка по Україні — SOLOHA."
        render("product.html", p["url"], p=p, cat=c, related=related[:8], crumbs=crumbs,
               title=f"{p['name']} — ціна {money(p['price'])} | SOLOHA", description=desc, priority="0.7", page_type="product")

    # info pages
    info = [
        ("about.html", "uk/eksperty-mebeli/", "Про нас — експерти меблів для сну | SOLOHA", "SOLOHA — магазин меблів для сну та меблевих тканин у Києві. Допоможемо підібрати кращі меблі без переплат: ліжка, матраци, дивани від 70+ фабрик."),
        ("promo.html", "uk/akcii-i-podarki/", "Акції та подарунки | SOLOHA", "Акції SOLOHA: знижка 5% на комплект «ліжко + матрац», програма лояльності, оплата частинами без переплат."),
        ("delivery.html", "uk/dostavka/", "Доставка, занос і збирання меблів — тарифи | SOLOHA", "Доставка меблів по Києву — 1200 грн, по Київській області — 1200 грн + 50 грн/км, по Україні — Нова Пошта, Delivery, догруз. Тарифи на занос і збирання."),
        ("payment.html", "uk/oplata-i-kredit/", "Оплата, розстрочка та знижки | SOLOHA", "Способи оплати в SOLOHA, оплата частинами на 5 платежів без переплат від ПриватБанку, Монобанку, ПУМБ та А-Банку, програма лояльності."),
        ("payonline.html", "uk/oplata-onlajn/", "Оплата онлайн — реквізити | SOLOHA", "Реквізити для оплати замовлення онлайн у магазині SOLOHA: оплата зі смартфона за посиланням або за IBAN."),
        ("warranty.html", "uk/garantiya/", "Гарантія на меблі | SOLOHA", "Гарантія на меблі в SOLOHA — 18 місяців з дня передачі виробу. Умови гарантійного обслуговування та експлуатації."),
        ("returns.html", "uk/obmen-i-vozvrat/", "Обмін та повернення | SOLOHA", "Умови обміну та повернення товару протягом 14 днів згідно із Законом «Про захист прав споживачів»."),
        ("fabric-guide.html", "uk/vybor-tkani-dlya-mebeli/", "Як обрати тканину для меблів — рекомендації | SOLOHA", "Рекомендовані тканини для меблів у бюджетному, середньому та преміум-сегменті: зносостійкість, щільність, антикіготь, відеоогляди."),
        ("contacts.html", "uk/kontakty/", "Контакти та шоурум у Києві | SOLOHA", "Шоурум SOLOHA: м. Київ, Дніпровська набережна 3А (є паркінг). Пн–Пт 10:00–18:00, Сб 10:00–19:00. Телефони, Viber, Telegram, як дістатися."),
        ("offer.html", "uk/dogovor-publichnoj-oferty/", "Договір публічної оферти | SOLOHA", "Договір публічної оферти інтернет-магазину SOLOHA."),
    ]
    for tpl, path, title, desc in info:
        render(tpl, path, title=title, description=desc, offer=PAGES["offer"], priority="0.5")

    # reviews
    render("reviews.html", "uk/otzivi/", title="Відгуки покупців про магазин SOLOHA", priority="0.6",
           description=f"{rstats['count']} відгуків покупців про магазин меблів SOLOHA: сервіс, якість товару та доставка.",
           reviews=reviews)
    # brands
    brands = sorted({re.sub(r"\s+", " ", b).strip() for b in SITE["brands"]}, key=lambda s: (not s[0].isascii(), s.lower()))
    groups = {}
    for b in brands:
        groups.setdefault(b[0].upper(), []).append(b)
    render("brands.html", "uk/brands/", title="Виробники меблів і тканин | SOLOHA", priority="0.4",
           description=f"Виробники, з якими працює SOLOHA: {len(brands)} фабрик ліжок, матраців, м'яких меблів та меблевих тканин.",
           groups=groups, brands_count=len(brands))
    render("404.html", "404.html", title="Сторінку не знайдено | SOLOHA", description="", noindex=True)

    # sitemap / robots
    today = date.today().isoformat()
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for path, pr in SITEMAP:
        sm.append(f"<url><loc>{BASE_URL}{path}</loc><lastmod>{today}</lastmod><priority>{pr}</priority></url>")
    sm.append("</urlset>")
    open(os.path.join(OUT, "sitemap.xml"), "w").write("\n".join(sm))
    open(os.path.join(OUT, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\nDisallow: /api/\n\nSitemap: {BASE_URL}sitemap.xml\n")
    open(os.path.join(OUT, ".nojekyll"), "w").write("")
    print("pages", len(SITEMAP) + 1)


if __name__ == "__main__":
    main()
