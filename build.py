#!/usr/bin/env python3
"""Builds the Love Shack static site into ./dist.

Edit content in data/*.json (menus, hours, FAQs, contact details), then run:
    python3 build.py
"""
import json, re, shutil, datetime, html, os
from pathlib import Path
from jinja2 import Environment, FileSystemLoader, select_autoescape

ROOT = Path(__file__).parent
DIST = Path(os.environ.get("OUT", ROOT / "dist"))
BASE = os.environ.get("BASE", "").rstrip("/")  # e.g. /loveshack-preview for a sub-folder preview
PREVIEW = bool(BASE) or bool(os.environ.get("NOINDEX"))
site = json.loads((ROOT / "data/site.json").read_text())
site["book_url_ot"] = site["book_url"]  # OpenTable (external)
site["book_url"] = "/book/"  # on-site booking page with the OpenTable widget
M = json.loads((ROOT / "data/menus.json").read_text())
menus, legend = M["menus"], M["legend"]
faqs = json.loads((ROOT / "data/faqs.json").read_text())
reviews = json.loads((ROOT / "data/reviews.json").read_text())
events_data = json.loads((ROOT / "data/events.json").read_text())
upcoming = sorted([e for e in events_data["events"] if e.get("date", "") >= datetime.date.today().isoformat()], key=lambda e: e["date"])[:3]
TODAY = datetime.date.today().isoformat()
BUILD_ID = datetime.datetime.now().strftime("%Y%m%d%H%M")


def money(v):
    """'4.5' -> '£4.50', '12' -> '£12'; in text, only bare price numbers get a £ (not 330ml, 4.4%, 6oz)."""
    def fmt(n):
        return f"£{float(n):.2f}" if "." in n else f"£{n}"
    s = str(v)
    if re.fullmatch(r"\d+(\.\d+)?", s):
        return fmt(s)
    return re.sub(r"(?<![\w.£])(\d+(?:\.\d+)?)(?![\d.]|%|ml|oz|g\b)", lambda m: fmt(m.group(1)), s)


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower().replace("'", "")).strip("-")


def img(file_id, w=1200, h=800):
    return f"{site['img_base']}{file_id}/v1/fill/w_{w},h_{h},al_c,q_80,enc_auto/{slug(file_id.split('~')[0])}.jpg"


P = site["photos"]


ALIAS = {"wings": "duck", "mushrooms": "ramen", "rum": "bloody-bar", "cocktail": "wonky", "cabbage": "potatoes",
         "english": "brulee", "bowl": "noodles", "tacos": "tickle", "salad": "kimchi", "spread": "bloody"}
# Photos Jamie asked to drop (Dec 2026). Anywhere they were used now shows the stand-in instead.
DROPPED = {"wonky": "stirred", "noodles": "g-trio", "ramen": "mushtoast", "ramen-side": "mushtoast", "ramen-top": "g-soup",
           "hispi": "cauli", "brulee": "g-toffee", "bloody": "bloody-bar", "smoothie": "g-sentia"}
ALL_PHOTOS = ["tickle", "mushtoast", "cauli", "frenchtoast", "karaage", "stirred", "skewers", "g-trio", "g-negroni",
              "bar-room", "sage-negroni", "g-burger", "lunch-spread", "g-umbrellas", "g-toffee", "g-lounge", "chicas", "savoy"]


def resolve(key):
    key = ALIAS.get(key, key)
    return DROPPED.get(key, key)


def ph(key, w=900, h=900):
    key = resolve(key)
    if P[key][0].startswith("wix:"):  # photos from the main grid on the old Wix homepage
        return f"https://static.wixstatic.com/media/f623b9_{P[key][0][4:]}~mv2.jpg/v1/fill/w_{w},h_{h},al_c,q_82,enc_auto/{key}.jpg"
    return f"/img/{P[key][0]}-{'l' if max(w, h) > 950 else 'm'}.jpg"


def alt(key):
    return P[resolve(key)][1]


def _pack(n, cols, rng, sizes):
    """Pack n tiles of random sizes into `cols` columns with no holes. Returns [(col, row, w, h)] or None."""
    height = [0] * cols
    out = []
    for i in range(n):
        lo = min(height); c = height.index(lo)
        room = 1
        while c + room < cols and height[c + room] == lo:
            room += 1
        w, h = rng.choice([s for s in sizes if s[0] <= room])
        out.append([c, lo, w, h])
        for k in range(c, c + w):
            height[k] = lo + h
    top = max(height)
    for c in range(cols):  # stretch the bottom tile of any short column down to the floor
        while height[c] < top:
            t = next((t for t in reversed(out) if t[0] <= c < t[0] + t[2] and t[1] + t[3] == height[c]), None)
            if not t or any(height[k] != height[c] for k in range(t[0], t[0] + t[2])) or t[3] >= 2:
                return None
            t[3] += 1
            for k in range(t[0], t[0] + t[2]):
                height[k] += 1
    return out


TALL = {"chicas", "g-burger"}


def collage(keys, cols=4):
    """Random mosaic: mixed big, wide, tall and small tiles that always fill the grid exactly.
    Desktop and mobile get separate layouts. Seeded by the photo list so a page is stable between builds."""
    import random
    keys = list(keys)
    rng = random.Random("|".join(keys))
    rng.shuffle(keys)
    big = [(1, 1)] * 7 + [(2, 1)] * 2 + [(1, 2)] * 2 + [(2, 2)]
    small = [(1, 1)] * 3 + [(2, 1), (1, 2)]
    desk = mob = None
    limit = -(-len(keys) * 3 // 8)  # keep the mosaic about as compact as a plain grid plus a few feature tiles
    tall = [i for i, k in enumerate(keys) if k in TALL]  # photos that must sit in a full-height portrait tile
    ok = lambda lay: lay and all(lay[i][2] == 1 and lay[i][3] == 2 for i in tall)
    while not ok(desk) or max(r + h for c, r, w, h in desk) > limit:
        desk = _pack(len(keys), 4, rng, big)
    while not ok(mob):
        mob = _pack(len(keys), 2, rng, small)
    attrs = []
    for (c, r, w, h), (mc, mr, mw, mh) in zip(desk, mob):
        attrs.append(f'class="tile" style="--c:{c+1};--r:{r+1};--w:{w};--h:{h};--mc:{mc+1};--mr:{mr+1};--mw:{mw};--mh:{mh}"')
    return list(zip(keys, attrs))


def ed(key, title, text, link=None, flip=False):
    """Knead/Hockley-style editorial row: big photo + text, with an overlapping second photo."""
    k2 = SECOND_ED.get(key)
    a = f'<a class="arrow" href="{link[1]}">{link[0]} <span aria-hidden="true">→</span></a>' if link else ""
    return (f'<section class="ed{" flip" if flip else ""}" data-rv><div class="ed-media">'
            f'<div class="ph e1" data-par="0.05"><img src="{ph(key, 1200, 1000)}" alt="{html.escape(alt(key))}" loading="lazy"></div>'
            + (f'<div class="ph e2" data-par="-0.06"><img src="{ph(k2, 700, 700)}" alt="{html.escape(alt(k2))}" loading="lazy"></div>' if k2 else "")
            + f'</div><div class="ed-text"><h2>{title}</h2>{text}{a}</div></section>')


SECOND_ED = {"duck": "kimchi", "noodles": "ramen", "smoothie": "brulee", "bloody-bar": "tickle", "ramen": "potatoes", "potatoes": "bloody", "wonky": "bloody-bar", "tickle": "wonky", "kimchi": "duck", "bloody": "smoothie"}


def img_raw(url):
    return url


for m in menus:
    for s in m["sections"]:
        s["id"] = slug(s["name"])

env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=select_autoescape(["html"]))
env.globals.update(ALL_PHOTOS=ALL_PHOTOS, collage=collage, ph=ph, alt=alt, P=P, site=site, menus=menus, legend=legend, img=img, img_raw=img_raw, build_id=BUILD_ID, year=datetime.date.today().year)

# ---------- structured data ----------
DAYMAP = {"Mo": "Monday", "Tu": "Tuesday", "We": "Wednesday", "Th": "Thursday", "Fr": "Friday", "Sa": "Saturday", "Su": "Sunday"}
ORG_ID = site["url"] + "/#restaurant"
address = {"@type": "PostalAddress", "streetAddress": site["address"]["street"], "addressLocality": site["address"]["locality"],
           "postalCode": site["address"]["postcode"], "addressCountry": site["address"]["country"]}
restaurant = {
    "@context": "https://schema.org", "@type": ["Restaurant", "BarOrPub"], "@id": ORG_ID,
    "name": site["name"], "description": site["description"], "url": site["url"] + "/",
    "telephone": site["phone_intl"], "email": site["emails"]["hello"], "address": address,
    "image": [ph(m["hero"], 1600, 1200) for m in menus],
    "logo": site["logo"], "servesCuisine": ["Vegan", "Plant-based", "Mushroom", "Cocktails"], "priceRange": "££",
    "acceptsReservations": site["book_url_ot"],
    "hasMenu": [{"@type": "Menu", "name": m["name"], "url": f"{site['url']}/menu/{m['slug']}/"} for m in menus],
    "openingHoursSpecification": [{"@type": "OpeningHoursSpecification", "dayOfWeek": [DAYMAP[d] for d in h["days"]], "opens": h["open"], "closes": h["close"]} for h in site["hours"]["venue"]],
    "sameAs": [site["instagram"], site["facebook"]],
    "amenityFeature": [{"@type": "LocationFeatureSpecification", "name": "Dog friendly", "value": True},
                       {"@type": "LocationFeatureSpecification", "name": "100% vegan", "value": True}],
    "potentialAction": {"@type": "ReserveAction", "target": {"@type": "EntryPoint", "urlTemplate": site["book_url_ot"], "actionPlatform": ["http://schema.org/DesktopWebPlatform", "http://schema.org/MobileWebPlatform"]}, "result": {"@type": "FoodEstablishmentReservation", "name": "Table booking"}},
}


def price_num(p):
    m = re.search(r"\d+(?:\.\d+)?", str(p or ""))
    return m.group(0) if m else None


def menu_ld(m):
    secs = []
    for s in m["sections"]:
        items = []
        for i in s["items"]:
            it = {"@type": "MenuItem", "name": i["n"]}
            if i.get("d"): it["description"] = i["d"]
            pn = price_num(i.get("p"))
            if pn: it["offers"] = {"@type": "Offer", "price": pn, "priceCurrency": "GBP"}
            diets = ["https://schema.org/VeganDiet"]
            if "GF" in (i.get("diet") or []): diets.append("https://schema.org/GlutenFreeDiet")
            it["suitableForDiet"] = diets
            items.append(it)
        sec = {"@type": "MenuSection", "name": s["name"], "hasMenuItem": items}
        if s.get("note"): sec["description"] = s["note"]
        secs.append(sec)
    return {"@context": "https://schema.org", "@type": "Menu", "name": f"Love Shack {m['name']}", "url": f"{site['url']}/menu/{m['slug']}/",
            "description": m["description"], "inLanguage": "en-GB", "hasMenuSection": secs,
            "mainEntityOfPage": f"{site['url']}/menu/{m['slug']}/", "isPartOf": {"@id": ORG_ID}}


def crumbs(*pairs):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": n + 1, "name": name, "item": site["url"] + path} for n, (name, path) in enumerate((("Home", "/"),) + pairs)]}


# ---------- chat data ----------
dishes = []
for m in menus:
    for s in m["sections"]:
        for i in s["items"]:
            dishes.append({"n": i["n"], "p": price_num(i.get("p")), "m": m["short"].lower(), "s": m["slug"]})
DAYS = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
venue_by_day = {h["days"][0]: h for h in site["hours"]["venue"]}
chat_data = {"faq": faqs, "dishes": dishes, "book": site["book_url_ot"], "hire": site["hire_url"], "events": site["events_url"],
             "maps": site["maps_url"], "base": BASE, "email": site["emails"]["hello"], "phone": site["phone"],
             "hours": [{"label": venue_by_day[d]["label"], "open": venue_by_day[d]["open"], "close": venue_by_day[d]["close"]} for d in DAYS]}
env.globals["chat_data"] = chat_data
env.globals["ls_config"] = {"ga4": site["analytics"].get("ga4_id", ""), "pixel": site["analytics"].get("meta_pixel_id", "")}
env.filters["money"] = money
env.globals["theme"] = os.environ.get("THEME", "")
env.globals["accent"] = os.environ.get("ACCENT", "")
MISSION = "Gently trying to normalise veganism by making delicious things without hurting animals or the planet."
env.globals["MISSION"] = MISSION
VENUE = ["video:dj-night", "v-gig", "v-bar", "tarot", "v-backbar", "bunker-crowd", "bunker-dance"]
def venue_gallery(keys=VENUE, title="The space", intro="Three exposed-brick Victorian railway arches: a candlelit restaurant, a cocktail bar, a lounge full of plants and old sofas, and The Bunker for gigs, parties and raves."):
    VLAB = {"dj-night": "Video: a DJ night in The Bunker with lights and a dancefloor", "whats-on": "Video: cocktails, natural wine and a night out at Love Shack"}
    def fig(i, k):
        if k.startswith("video:"):
            v = k[6:]
            return f'<figure class="vg-{i} vg-video"><video autoplay muted loop playsinline preload="metadata" poster="/video/{v}.jpg" aria-label="{VLAB.get(v, "Video at Love Shack")}"><source src="/video/{v}.mp4" type="video/mp4"></video></figure>'
        return f'<figure class="vg-{i}"><img src="{ph(k, 1200, 1200) if i == 0 else ph(k, 900, 900)}" alt="{html.escape(alt(k))}" loading="lazy"></figure>'
    figs = "".join(fig(i, k) for i, k in enumerate(keys))
    return f'<section class="venue-gal" aria-label="{html.escape(title)}"><div class="vg-head"><h2>{title}</h2><p>{intro}</p></div><div class="vg-grid">{figs}</div></section>'
env.globals["venue_gallery"] = venue_gallery

# ---------- fungi & pickles ----------
FUNGI_RX = re.compile(r"mushroom|oyster|lion'?s mane|shiitake|chaga|reishi|cordyceps|portobello", re.I)
PICKLE_RX = re.compile(r"pickl|kimchi|sauerkraut|ferment|brine|shrub", re.I)


def find_items(rx, menu_slugs=None, sections=None, exclude=()):
    out = []
    for m in menus:
        if menu_slugs and m["slug"] not in menu_slugs:
            continue
        for s in m["sections"]:
            if sections and s["name"] not in sections:
                continue
            for i in s["items"]:
                if i["n"] in exclude:
                    continue
                if rx.search(i["n"] + " " + i.get("d", "")):
                    out.append(dict(i, menu=m, sec=s))
    return out


def fp_rows(items):
    rows = []
    for i in items:
        price = money(i["pt"]) if i.get("pt") else money(i["p"])
        rows.append(f'<li><a href="/menu/{i["menu"]["slug"]}/#{i["sec"]["id"]}"><span class="fp-n">{html.escape(i["n"])}</span>'
                    f'<span class="fp-p">{price}</span><span class="fp-d">{html.escape(re.sub(r"\s*\((?:[A-Z][a-z]?(?:,\s*)?)+\)", "", i.get("d", "")))}</span>'
                    f'<span class="fp-m">{i["menu"]["short"]} · {html.escape(i["sec"]["name"])}</span></a></li>')
    return '<ul class="fp-list">' + "".join(rows) + "</ul>"


fungi_food = find_items(FUNGI_RX, ("evening", "brunch", "lunch"), exclude=("Eggs Benedict", "Whole Lotta Love"))
fungi_drink = find_items(FUNGI_RX, ("drinks",))
pickle_backs = find_items(PICKLE_RX, ("drinks",), ("Pickle Backs",))
pickle_cocktails = find_items(PICKLE_RX, ("drinks",), ("Pickled Concoctions",))
pickle_food = find_items(PICKLE_RX, ("evening",), exclude=("Tofu Karaage", "Pani Puri", "Beyond Meat Cheese Burger"))
FP = {"fungi_n": len(fungi_food) + len(fungi_drink), "pickle_n": len(pickle_backs) + len(pickle_cocktails) + len(pickle_food)}
env.globals["FP"] = FP

pages = []  # (path, priority)


def write(path, tpl, **ctx):
    out = DIST / path.strip("/") / "index.html" if not path.endswith(".html") else DIST / path.strip("/")
    out.parent.mkdir(parents=True, exist_ok=True)
    ctx.setdefault("jsonld", [])
    text = env.get_template(tpl).render(path=path, **ctx)
    if BASE:
        text = re.sub(r'(href|src|action|poster)="/(?!/)', lambda m: f'{m.group(1)}="{BASE}/', text)
        text = text.replace('url(/video/', f'url({BASE}/video/')
    if PREVIEW:
        text = text.replace('<meta name="robots" content="index, follow, max-image-preview:large">', '<meta name="robots" content="noindex, nofollow">')
    out.write_text(text)
    if not path.endswith(".html"):
        pages.append(path)


SECOND = {"wonky": "bloody", "bloody-bar": "tickle", "potatoes": "kimchi", "kimchi": "noodles", "tickle": "wonky", "brulee": "smoothie", "duck": "potatoes", "noodles": "ramen", "ramen": "brulee", "bloody": "potatoes", "smoothie": "duck"}
PHOTOS_8 = ["g-trio", "g-salad", "sage-negroni", "g-negroni", "g-toffee", "tickle", "mushtoast", "bar-room"]
PHOTOS_6 = ["g-lounge", "kimchi", "g-umbrellas", "g-burger", "tickle", "cauli"]


def page(path, h1, title, description, body, section=None, lead=None, ctas=None, extra_ld=None, hero_img=None, strip=None, hero_img2=None):
    ld = [crumbs((h1, path))] + (extra_ld or [])
    write(path, "page.html", h1=h1, title=title, description=description, body=body, section=section, lead=lead, ctas=ctas, jsonld=ld, hero_img=hero_img, hero_img2=hero_img2 or SECOND.get(hero_img), strip=strip, og_image=hero_img)


if DIST.exists():
    shutil.rmtree(DIST)
shutil.copytree(ROOT / "static", DIST)

# ---------- home ----------
by_name = {i["n"]: i for m in menus for s in m["sections"] for i in s["items"]}
faves = [by_name[n] for n in ["No Sin Duck Pancakes", "Tofu Karaage", "Tickle My Pickle", "Hot Honey & Kimchi Chick'n Burger"]]
website_ld = {"@context": "https://schema.org", "@type": "WebSite", "name": "Love Shack", "url": site["url"] + "/", "publisher": {"@id": ORG_ID}}
write("/", "home_min.html" if os.environ.get("THEME") == "madre" else "home.html", title="Love Shack London | Vegan Restaurant, Mushroom & Pickle Cocktail Bar & Event Space E2",
      description="100% vegan restaurant, cocktail bar and events space in railway arches at Cambridge Heath, E2. Mushroom wings, weekend brunch, pickle backs and Mushroom Mondays. Book a table.",
      faves=faves, faqs=faqs, reviews=reviews, upcoming=upcoming, jsonld=[restaurant, website_ld])

# ---------- menus ----------
HUB_IMG = {"drinks": "tickle"}  # the page hero already shows the Negroni
hub = "".join(
    f'<a class="card-link" href="/menu/{m["slug"]}/"><div class="ph" style="height:380px"><img src="{ph(HUB_IMG.get(m["slug"], m["hero"]), 600, 760)}" alt="{html.escape(alt(HUB_IMG.get(m["slug"], m["hero"])))}" loading="lazy"></div>'
    f'<h2 class="cap">{m["name"]}</h2><p class="sub" style="margin:4px 0 0">{m["served"]}</p><p style="margin:8px 0 0">{html.escape(m["description"])}</p></a>'
    for m in menus)
page("/menu/", "Food & Drink", "Vegan Menus: Dinner, Brunch, Lunch & Cocktails | Love Shack",
     "All Love Shack menus in one place: vegan evening menu, weekend brunch, Sri Lankan weekday lunch, cocktails and drinks. Cambridge Heath, East London.",
     f'<div class="grid">{hub}</div><a class="fp-strip" href="/fungi-and-pickles/"><span>Fungi &amp; Pickles</span><span>Every mushroom and pickle dish, drink and pickle back in one place →</span></a><p style="margin-top:48px;max-width:720px">Everything we serve is 100% vegan. Dishes are labelled for gluten, nuts, soy, sesame, mustard and coconut, and you can filter each menu. Please tell us about any allergies before you order. Full details are in our <a href="/allergens/">allergen guide &amp; PDF menus</a>.</p>',
     section="menu", lead="Fungi-fanatical food, pickled concoctions and cocktails, all 100% vegan.", ctas=[("Book a table", site["book_url"], "btn-ink")], hero_img="g-trio", hero_img2="g-negroni", strip=PHOTOS_8)
for m in menus:
    write(f"/menu/{m['slug']}/", "menu.html", m=m, section="menu", og_image=m["hero"],
          title=f"{m['title']} | Love Shack, Cambridge Heath E2", description=m["description"],
          jsonld=[menu_ld(m), crumbs(("Menus", "/menu/"), (m["short"], f"/menu/{m['slug']}/"))])

# ---------- content pages ----------
def wx(fid, w, h, ext="jpg", mode="fill"):
    return f"https://static.wixstatic.com/media/{fid}/v1/{mode}/w_{w},h_{h},q_82,enc_auto/image.{ext}"
AB = {
 "founders": ("f623b9_eaace294bd2e49619dfd6d81a57ba4c8~mv2.png", "The Love Shack founders behind a juice stall piled with coconuts and fruit, in the early days"),
 "build": ("f623b9_ca552ad9fe4941c0a97345ebcf6e00a5~mv2.png", "Building Love Shack's garden by hand from pallets and timber in Cambridge Heath"),
 "garden": ("f623b9_2351a721ef204431a5407edd782c70b9~mv2.png", "In the finished Love Shack garden under the railway, with a dog on a lead"),
 "rave": ("f623b9_c158de8c64a04f6c84d9a1a48acb7baf~mv2.jpg", "A packed night under the lit brick arch at Love Shack"),
 "mending": ("f623b9_d45681aa4ef842dabc1b18645b11991b~mv2.png", "The Mending Station at a Love Shack community event"),
 "latte": ("f623b9_f310f4e31693466dacb4118b4049ae77~mv2.png", "A pink latte served in the Love Shack garden"),
 "life": ("f623b9_17d801ccc95d4b2ba7a75db38b9a8154~mv2.png", "The Love Shack team at a climate march with a Choose Life sign"),
}
STK = {k: f"https://static.wixstatic.com/media/{v}/v1/fit/w_360,h_360,q_85,enc_auto/image.png" for k, v in {
 "daisy": "f623b9_2e33c96e8a9346ba9a83997ee5dd4836~mv2.png", "sun": "f623b9_68d25958499141e39e21bb76672084e7~mv2.png",
 "shrooms": "f623b9_300ddea7a5984c17aaa2e9093670a610~mv2.png", "smiley": "f623b9_ed984ac5194f49a7ae193a7cad7dfef5~mv2.png",
 "toadstool": "f623b9_fb6facf2ab784da998fd775f3e702fef~mv2.png", "peace": "f623b9_2d7469149f5447508f581c5c82f711fc~mv2.png"}.items()}
def abph(k, w=900, h=1000):
    fid, a = AB[k]
    return f'<figure class="ab-ph"><img src="{wx(fid, w, h)}" alt="{html.escape(a)}" loading="lazy" width="{w}" height="{h}"></figure>'
def stk(k, cls):
    return f'<img class="stk {cls}" src="{STK[k]}" alt="" aria-hidden="true" loading="lazy">'
about = f"""<div class="ab">
<section class="ab-row">
  <div class="ab-copy">{stk('sun','stk-tr')}
    <h2>Let's start with the name</h2>
    <p>As much as it amuses us when people burst into song when walking past, a bricks &amp; mortar tribute to the B-52's was neigh our intention. Or perhaps somewhere deep in our subconscious it was: listen to the lyrics and a lot rings true.</p>
    <p>A retrofitted likeness if you will, but also undeniably in harmony with our dreams to create a space of peace, love &amp; community.</p>
  </div>
  {abph('founders', 900, 870)}
</section>
<section class="ab-row flip">
  <div class="ab-copy">{stk('daisy','stk-bl')}
    <h2>A space like no other</h2>
    <p>We set out to build a space like no other, a place where you walk through the door and are made to feel instantly welcomed and appreciated, where the service is as familiar on your 1st visit as it is on your 100th.</p>
    <p>Where like-minded vegans, and more importantly, non-vegans, could come and enjoy incredible food cooked and prepared by passionate chefs, baristas and mixologists, and where you could come to a talk on mushroom cultivation one day and a rave the next.</p>
    <p>A space that would educate, inspire and change opinions, whilst at the same time keeping things informal and fun.</p>
  </div>
  {abph('rave', 900, 680)}
</section>
<section class="ab-row">
  <div class="ab-copy">{stk('toadstool','stk-tr')}
    <h2>Not Cambridge, not a heath</h2>
    <p>When we found this little rundown patch of land on the outskirts of Shoreditch in Cambridge Heath, which, it was recently pointed out, is nothing like either Cambridge, nor a heath, it was not in the best state. But ever the optimists, we took a punt, and applied a 'build it and they <em>might</em> come' attitude.</p>
    <p>Love Shack was a car garage in a previous life, complete with wall-to-ceiling mirrors, and after that had taken many shapes, chewed up and spat out many previous tenants, and was nothing but an empty shell, with dangerous electrics, free-roaming waste water pipes and a large hole in the kitchen floor as a result.</p>
  </div>
  {abph('build', 900, 1100)}
</section>
<section class="ab-row flip">
  <div class="ab-copy">{stk('shrooms','stk-tr')}
    <h2>The pop-up that stayed up</h2>
    <p>We'd fallen in love with the place way before we got close to figuring out how on earth we could afford it. We sold pretty much everything we had, battened down the hatches and hit the streets looking for abandoned treasure so any customers we did get could at least sit down.</p>
    <p>'Build it and they will come' was a phrase bandied around any time the magnitude of the project hit and humbled us.</p>
    <p>Following this dream with absolutely nothing but passion in our corner, the potential pushed us in and our naivety held our head under. "We're the pop-up that stayed up," we would tell all new customers.</p>
  </div>
  {abph('garden', 900, 1100)}
</section>
<blockquote class="ab-quote">{stk('smiley','stk-q')}<p>We were once described as "aggressively anti-corporate". It was one of the best compliments we've ever received!</p></blockquote>
<section class="ab-row">
  <div class="ab-copy">
    <h2>Learning the ropes</h2>
    <p>Our mission is to provide the very best hospitality we can and to create a culture where every team member goes above and beyond to make every customer feel comfortable enough to have an incredible time with us.</p>
    <p>We've learnt the ropes on the go, learned how to make new rope, tripped over a lot of ropes and have climbed a mountain with no ropes at all. It's been quite the journey.</p>
    <p>Navigating a pandemic, near-constant building, fixing and tinkering, learning how to run a restaurant, how to manage an ever-growing team: it's a lot. Particularly whilst trying to add balance to the mix and enjoy everything from the interactions with our beautiful customers, through to incredible events, friendships, nights spent putting the world to rights, and nights in, spent dancing like the world was about to end.</p>
  </div>
  <div class="ab-pair">{abph('mending', 600, 800)}{abph('latte', 600, 800)}</div>
</section>
<section class="ab-row flip" id="mission">
  <div class="ab-copy">{stk('peace','stk-tr')}
    <h2>What we stand for</h2>
    <p>As individuals and as a business, the protection of animals and our planet are of paramount importance, and these ethics underlie everything we do. Our menu is shaped by these decisions and so are our actions. Harking back to our first few penniless weeks and months (and years), we still reuse, repurpose and recycle everything we possibly can.</p>
    <p>Our mission with Love Shack is to take over the world (in a very nice way) by becoming a global space for positive disruption, social action and universal love. We do this by creating a new sustainable community, movement and culture to challenge stale and conventional systems. As a result we inspire and empower every single person to live with love and harmony with themselves, others and the planet.</p>
  </div>
  {abph('life', 900, 1000)}
</section>
<section class="ab-end">
  <p>We started this place with no money and built everything ourselves from the ground up. Our dreams are gigantic and our passion is still endless.</p>
  <p>We adore what we do, and if you get a feel of that and would like to hop on for the ride and invest in us, <a href="mailto:{site['emails']['hello']}">drop us a line</a>. We have plenty of space aboard this funny old ship.</p>
  <p class="ab-sign">Make yourselves at home and enjoy your stay.<br>Love Shack x</p>
  <p style="margin-top:32px;display:flex;flex-wrap:wrap;gap:12px;justify-content:center"><a class="btn btn-pink" href="{site['book_url']}">Book a table</a><a class="btn btn-ghost" href="/mission/">Our mission &amp; suppliers</a></p>
</section>
</div>"""
page("/about/", "About Love Shack", "About Love Shack | Vegan Restaurant in Railway Arches, Hackney & Bethnal Green",
     "The story of Love Shack: a former car garage in Cambridge Heath turned into a 100% vegan restaurant, cocktail bar and events space. Our mission and values.",
     about, section="about", lead="A former car garage turned fungi-fanatical vegan restaurant, cocktail bar and events space. The pop-up that stayed up.")

cc_rows = "".join(f'<div style="background:#fff;padding:24px;border:2px solid var(--ink)"><h3 style="font-size:22px;margin:0 0 6px">{c["label"]}</h3><p style="margin:0">{c["text"]}</p></div>' for c in legend["climate"]["icons"])
CC_COMPARE = [("Lion's Mane Steak, Roast Vegetables & Chimichurri", "Lion's Mane steak", "beef steak"),
              ("No Sin Duck Pancakes", "No Sin Duck Pancakes", "crispy duck pancakes"),
              ("Tofu Karaage", "Tofu Karaage", "chicken karaage")]
cc_table = '<div class="cc-table-wrap"><table class="cc-table"><caption>Three of our dishes against the meat versions</caption><thead><tr><th scope="col">Dish</th>' + "".join(f'<th scope="col">{html.escape(c["label"])}</th>' for c in legend["climate"]["icons"]) + '</tr></thead><tbody>' \
    + "".join(f'<tr><th scope="row">{html.escape(short)} <span>vs {html.escape(vs)}</span></th>' + "".join(f"<td>{html.escape(v)}</td>" for v in by_name[n]["cc"]) + "</tr>" for n, short, vs in CC_COMPARE) + "</tbody></table></div>"
impact = f"""<div class="prose">
<p style="font-size:20px">We're here to show you how good vegan food can be. We also want to be transparent about how small changes in what we eat can make a big difference to the planet, so every dish on our food menus carries five numbers.</p></div>
<div class="grid" style="margin:40px 0">{cc_rows}</div>
<div class="prose">
<h2>Why it matters</h2>
<p>The last 11 consecutive years rank as the hottest ever recorded. Wildfires, droughts, failing crops and rising seas are becoming the new normal, and the food system is one of the biggest levers we have.</p>
<h2>The evidence</h2>
<ul>
<li><strong>38,700 farms studied</strong>: Poore &amp; Nemecek (2018), <em>Science</em>, the largest analysis of food's environmental impact.</li>
<li><strong>55,504 UK people tracked</strong>: Oxford University (2023), <em>Nature Food</em>, comparing the environmental impact of vegan, vegetarian, fish-eating and meat-eating diets.</li>
<li><strong>8 peer-reviewed studies</strong> in total underpin our numbers, including work published in <em>Science</em> and <em>The Lancet</em>.</li>
</ul>
<h2>How three of our dishes compare</h2>
</div>
{cc_table}
<p style="margin-top:32px"><a class="btn btn-pink" href="/menu/evening/">See every dish's Climate Count on the evening menu</a></p>"""
page("/impact/", "The Climate Count", "The Climate Count: Our Vegan Food's Environmental Impact | Love Shack",
     "Love Shack's Climate Count shows the water, emissions, deforestation and biodiversity saving of every vegan dish compared with its meat equivalent, backed by peer-reviewed research.",
     impact, lead="You've seen a calorie count on a menu. This is a Climate Count.", hero_img="g-salad", hero_img2="g-cabbage", strip=PHOTOS_6)

suppliers = ('<div class="prose" style="margin-bottom:72px"><p style="font-size:20px">We\'d always rather work with suppliers who are smaller, artisanal and as local as possible.</p>'
             '<p>When we choose who to work with we look beyond the product. Is the business vegan? Where do the ingredients come from and how transparent is the supply chain? How is it packaged, delivered and produced? And does it fit who we are?</p></div>'
             + ed("noodles", "Tofu from round the corner", "<p>Our tofu is made with European soya beans by a producer about a mile away on Brick Lane.</p>")
             + ed("smoothie", "Sanctuary Coffee", "<p>Sanctuary Coffee donates £1 from every kilo sold to animal sanctuaries. We serve it with UK-made Moma oat milk.</p>", flip=True)
             + ed("bloody-bar", "Jiddler\'s Tipple", "<p>Award-winning, gluten-free, carbon-negative craft beer brewed in North London.</p>")
             + ed("ramen", "The Fungi Folk", "<p>Our cordyceps come from The Fungi Folk in Wales, the backbone of our mushroomy drinks.</p>", flip=True)
             + ed("potatoes", "Friends &amp; neighbours", "<p>Some of the first products we ever stocked came from friends\' small businesses, and we still love championing them.</p>"))
mission_body = f"""<section class="mission-hero"><p class="eyebrow">[ Our mission ]</p><blockquote><p>{MISSION}</p></blockquote></section>
<div class="values">
  <div><h3>Hospitality first</h3><p>The very best hospitality we can give, from a team that goes above and beyond so every guest feels comfortable enough to have an incredible time. As familiar on your 1st visit as on your 100th.</p></div>
  <div><h3>Animals &amp; the planet</h3><p>Protecting animals and our planet underlies everything we do. Our menu is shaped by it, every dish carries a <a href="/impact/">Climate Count</a>, and we still reuse, repurpose and recycle everything we possibly can.</p></div>
  <div><h3>Positive disruption</h3><p>A space for social action and universal love: building a sustainable community, movement and culture that challenges stale, conventional systems, from mushroom talks to raves.</p></div>
</div>
<section id="suppliers" class="sup-head"><h2>Our suppliers</h2></section>
{suppliers}"""
page("/mission/", "Mission & Suppliers", "Our Mission & Suppliers | Love Shack, Vegan Restaurant E2",
     "Love Shack's mission: gently trying to normalise veganism by making delicious things without hurting animals or the planet. Plus the small, local suppliers we work with.",
     mission_body, section="about", lead="Why we do what we do, and who we do it with.")
# old suppliers address forwards to the shared page
sup_redirect = '<p>Our suppliers now share a page with our mission. <a href="/mission/#suppliers">Take me there</a>.</p><script>location.replace(document.querySelector(\'a[href$="/mission/#suppliers"]\').href);</script>'
page("/suppliers/", "Our Suppliers", "Our Suppliers | Love Shack", "Love Shack's suppliers.", sup_redirect, section="about")
pages.remove("/suppliers/")

E0 = site["emails"]
EV = site["hire_url"].rstrip("/")
BOOK_EV = EV + "/#enquire"
H = site["hire"]


def specs(rows):
    return '<ul class="specs">' + "".join(f'<li><span class="n">{n}</span><span class="l">{l}</span></li>' for n, l in rows) + "</ul>"


def ptable(rows):
    return '<table class="ptable"><tbody>' + "".join(f"<tr><th scope=\"row\">{a}</th><td>{b}</td></tr>" for a, b in rows) + "</tbody></table>"


hire = venue_gallery(title="Have a look round", intro="The Bunker, the bar, the lounge and the arches. All of it can be yours for the night.") + (f'''<section class="space" data-rv>
<p class="eyebrow">The hidden arch</p><h2 class="cap">The Bunker</h2>
{specs([(c["n"], c["l"]) for c in H["bunker"]["capacity"]])}
<div class="space-body"><div class="prose"><p>{H["bunker"]["about"]}</p>
<ul>{"".join(f"<li>{x}</li>" for x in H["bunker"]["good_for"])}</ul>
<p><a class="arrow" href="{EV}/bunker">See The Bunker <span aria-hidden="true">→</span></a></p></div>
<div class="pair"><div class="ph p1" data-par="0.05"><img src="{ph('v-dance',900,1100)}" alt="{alt('v-dance')}" loading="lazy"></div><div class="ph p2"><img src="{ph('v-backbar',600,600)}" alt="{alt('v-backbar')}" loading="lazy"></div></div></div>
</section>

<section class="space" data-rv>
<p class="eyebrow">Full venue hire</p><h2 class="cap">The whole place</h2>
{specs([(c["n"], c["l"]) for c in H["venue"]["capacity"]])}
<div class="space-body"><div class="prose"><p>{H["venue"]["about"]}</p>
<ul>{"".join(f"<li>{x}</li>" for x in H["venue"]["good_for"])}</ul>
<p><a class="arrow" href="{BOOK_EV}">Enquire about the full site <span aria-hidden="true">→</span></a></p></div>
<div class="pair"><div class="ph p1" data-par="0.05"><img src="{ph('v-gig',900,1100)}" alt="{alt('v-gig')}" loading="lazy"></div><div class="ph p2"><img src="{ph('v-bar',600,600)}" alt="{alt('v-bar')}" loading="lazy"></div></div></div>
</section>

<section class="occasions" data-rv><h2 class="cap">What are you planning?</h2><div class="occ-grid">'''
        + "".join(f'<a class="occ" href="{EV + o["href"] if o["href"].startswith("/") else o["href"]}"><span class="tag">{o["tag"]}</span><h3>{o["title"]}</h3><ul>{"".join(f"<li>{x}</li>" for x in o["items"])}</ul><span class="from">{o["from"]}</span><span class="go">{o["cta"]} →</span></a>' for o in H["occasions"])
        + f'''</div></section>

<section class="hire-cols" data-rv>
<div><h2 class="cap">Hire fees</h2>{ptable([(r["when"], r["price"]) for r in H["fees"]])}<p class="small">{H["fees_note"]}</p></div>
<div><h2 class="cap">In every hire</h2><ul class="ticks">{"".join(f"<li>{x}</li>" for x in H["included"])}</ul>
<h3>Add-ons</h3>{ptable([(a["what"], a["price"]) for a in H["addons"]])}</div>
</section>

<section class="hire-cols" data-rv>
<div><h2 class="cap">Food for a crowd</h2><p>All from our own kitchen, 100% plant-based. Pre-order at least 7 days before; groups of 15+ must pre-order. Food counts towards your minimum bar spend.</p>{ptable([(f["what"], f["price"]) for f in H["food"]])}</div>
<div><h2 class="cap">Kids parties</h2><p>{H["kids"]["about"]}</p>{ptable([(k["what"], k["price"]) for k in H["kids"]["packages"]])}<p><a class="arrow" href="{EV}/kids">See kids parties <span aria-hidden="true">→</span></a></p></div>
</section>

<section class="essentials" data-rv><h2 class="cap">What you need to know</h2><div class="steps">'''
        + "".join(f'<div class="step"><span class="num">{i:02d}</span><h3>{e["q"]}</h3><p>{e["a"]}</p></div>' for i, e in enumerate(H["essentials"], 1))
        + f'''</div></section>

<div class="gift-cta" data-rv><div><h2 class="cap">Tell us about your night</h2><p>Five quick steps on our events site. £50 holds your date for 48 hours while we confirm and send the proposal.</p></div>
<a class="btn" href="{BOOK_EV}">Start your enquiry</a></div>''')

venue_ld = {"@context": "https://schema.org", "@type": "EventVenue", "@id": f"{site['url']}/venue-hire/#bunker", "name": "The Bunker at Love Shack",
            "description": H["bunker"]["about"], "maximumAttendeeCapacity": 150, "containedInPlace": {"@id": ORG_ID},
            "address": {"@type": "PostalAddress", "streetAddress": site["address"]["street"], "addressLocality": "London", "postalCode": site["address"]["postcode"], "addressCountry": "GB"},
            "url": f"{site['url']}/venue-hire/", "sameAs": EV + "/bunker"}
whole_ld = {"@context": "https://schema.org", "@type": "EventVenue", "name": "Love Shack (whole venue hire)", "maximumAttendeeCapacity": 250,
            "description": H["venue"]["about"], "containedInPlace": {"@id": ORG_ID}, "url": f"{site['url']}/venue-hire/"}
hire_faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": e["q"], "acceptedAnswer": {"@type": "Answer", "text": e["a"]}} for e in H["essentials"]]}
page("/venue-hire/", "Venue Hire", "Venue Hire East London | The Bunker Private Party Venue, Railway Arches | Love Shack",
     "Hire The Bunker (up to 150) or the whole Love Shack (up to 250) in Cambridge Heath, E2: three Victorian railway arches, cocktail bar, PA and lighting, vegan food. Evening hire from £150.",
     hire, section="hire", lead="Three Victorian railway arches in Cambridge Heath. Book The Bunker, our hidden arch behind the bookshelf, or take the whole lot. Tell us what you\'re planning and we\'ll sort the rest.",
     ctas=[("Check dates & book", BOOK_EV, "btn-ink"), ("Hire FAQ", EV + "/#faq", "btn-ghost")], hero_img="bar-room", hero_img2="g-umbrellas", extra_ld=[venue_ld, whole_ld, hire_faq_ld])

E = site["emails"]
contact = f"""<div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:40px">
<div><h2 style="font-size:40px;margin-bottom:16px">Say <span class="accent">ahoy</span></h2>
<dl style="margin:0;display:grid;gap:12px">
<div><dt class="groove">General</dt><dd style="margin:0"><a href="mailto:{E['hello']}">{E['hello']}</a> · <a href="tel:{site['phone_intl']}">{site['phone']}</a></dd></div>
<div><dt class="groove">Large group dining (15+)</dt><dd style="margin:0"><a href="mailto:{E['events']}">{E['events']}</a></dd></div>
<div><dt class="groove">Venue hire, promoters &amp; gigs</dt><dd style="margin:0"><a href="mailto:{E['hire']}">{E['hire']}</a></dd></div>
<div><dt class="groove">Jobs</dt><dd style="margin:0"><a href="mailto:{E['jobs']}">{E['jobs']}</a></dd></div>
<div><dt class="groove">Operations &amp; suppliers</dt><dd style="margin:0"><a href="mailto:{E['operations']}">{E['operations']}</a></dd></div>
</dl></div>
<form name="contact" method="POST" action="/thanks/" data-netlify="true" netlify-honeypot="bot-field" style="display:grid;gap:16px">
<input type="hidden" name="form-name" value="contact"><p class="vh"><label>Leave this empty <input name="bot-field"></label></p>
<div class="field"><label for="c-name">Your name</label><input id="c-name" name="name" autocomplete="name" required></div>
<div class="field"><label for="c-email">Email</label><input id="c-email" name="email" type="email" autocomplete="email" required></div>
<div class="field"><label for="c-msg">Message</label><textarea id="c-msg" name="message" rows="5" required></textarea></div>
<button class="btn btn-pink" type="submit">Send message</button>
<p style="margin:0;font-size:14px">To book a table, use our <a href="{site['book_url']}">booking page</a>.</p>
</form></div>
<div id="hours" class="bg-ink" style="margin-top:72px;padding:clamp(24px,5vw,48px)">
<h2 style="font-size:40px;margin-bottom:28px">Hours &amp; <span class="mustard">location</span></h2>
{env.get_template('_hours.html').render()}
<p style="margin-top:28px"><a class="btn btn-pink" href="{site['maps_url']}">Open in Google Maps</a></p></div>
<div class="getting-here">
<div class="map"><iframe title="Map showing Love Shack at Cambridge Heath Road, London E2 9HA" src="https://maps.google.com/maps?q=Love+Shack,+Arch+298-299+Cambridge+Heath+Road,+London+E2+9HA&amp;z=16&amp;output=embed" loading="lazy"></iframe></div>
<div class="prose"><h2>Getting here</h2>
<ul>
<li><strong>Overground:</strong> Cambridge Heath station is right next to us, about 5 minutes from Liverpool Street.</li>
<li><strong>Tube:</strong> Bethnal Green (Central line) is a 5-minute walk.</li>
<li><strong>Bus:</strong> the 106, 254, 388 and D6 stop at Cambridge Heath Station, right outside. The 26 and 55 stop round the corner on Hackney Road. Night buses: N253, N26 and N55.</li>
<li><strong>Bike:</strong> flat and quick from Shoreditch, Dalston and Mile End.</li>
<li><strong>Step-free access:</strong> there's a small step at the entrance and we have a ramp for wheelchairs and mobility scooters. Just ask, or call ahead on <a href="tel:{site['phone_intl']}">{site['phone']}</a>.</li>
<li><strong>Dogs:</strong> very welcome.</li>
</ul></div></div>"""
page("/contact/", "Find Us", "Contact & Opening Hours | Love Shack, Cambridge Heath Road, London E2 9HA",
     "Find Love Shack at Arch 298–299, Cambridge Heath Road, London E2 9HA. Opening hours, food service times, phone, email and directions.",
     contact, section="contact", hero_img="g-umbrellas", hero_img2="g-sentia", lead=f"{site['address']['street']}, {site['address']['locality']} {site['address']['postcode']}. Halfway between Bethnal Green and Hackney.")

faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in faqs]}
faq_body = '<div class="faq" style="max-width:860px">' + "".join(f'<details><summary>{html.escape(f["q"])}</summary><p>{html.escape(f["a"])}</p></details>' for f in faqs) + "</div>" \
    + f'<p style="margin-top:40px">Still stuck? Email <a href="mailto:{E["hello"]}">{E["hello"]}</a> or call <a href="tel:{site["phone_intl"]}">{site["phone"]}</a>.</p>'
page("/faq/", "FAQs", "FAQs: Bookings, Dogs, Allergies, Groups & More | Love Shack",
     "Answers to common questions about Love Shack: bookings, opening hours, dogs, gluten-free and allergies, large groups, cakes, payment and private hire.",
     faq_body, lead="Everything you wanted to know, and a few things you didn't.", extra_ld=[faq_ld], hero_img="g-burger", hero_img2="g-toffee", strip=PHOTOS_6)

# ---------- large groups ----------
gift_url = site.get("gift_url") or f"mailto:{E['hello']}?subject=Gift%20voucher"
groups = ('<div class="prose" style="margin-bottom:72px"><p style="font-size:20px">Birthdays, leaving dos, team nights and long-table feasts. Smaller groups can <a href="' + site["book_url"] + '">book online</a>. For 15 or more, tell us what you\'re planning below and the events team will set it up.</p></div>'
          + ed("duck", "Long-table feasts", "<p>Tables of 15 or more pre-order from the food menu, so every plate lands together and nobody waits. Sharing plates, mushroom wings, duck pancakes, the lot.</p>", ("Send an enquiry", "#enquire"))
          + ed("bunker-dance", "Drinks &amp; dancing", "<p>Drinks-only groups over 15 need a heads-up so we can save you space. For something more private, The Bunker hides behind a bookcase with its own bar.</p>", ("Send an enquiry", "#enquire"), flip=True)
          + ed("bar-room", "Take over the whole place", "<p>Three arches, a cocktail bar, a garden and a vegan kitchen for up to 250 guests, with nobody else on site.</p>", ("Venue hire", "/venue-hire/"))
          + f"""<div id="enquire" class="enquire" data-rv>
<div><h2 class="cap">Group enquiry</h2><p>Fill this in and the events team will email you back with availability and next steps. Prefer email? <a href="mailto:{E['events']}">{E['events']}</a></p>
<ul class="ticks"><li>15+ guests: food pre-order</li><li>Drinks-only 15+: let us know first</li><li>Everything's vegan, including any cake you bring</li><li>Dogs welcome</li></ul></div>
<form name="group-booking" data-track-form="group_enquiry" method="POST" action="/thanks/" data-netlify="true" netlify-honeypot="bot-field" class="form-grid">
<input type="hidden" name="form-name" value="group-booking"><p class="vh"><label>Leave this empty <input name="bot-field"></label></p>
<div class="field"><label for="g-name">Your name</label><input id="g-name" name="name" autocomplete="name" required></div>
<div class="field"><label for="g-email">Email</label><input id="g-email" name="email" type="email" autocomplete="email" required></div>
<div class="field"><label for="g-phone">Phone</label><input id="g-phone" name="phone" type="tel" autocomplete="tel"></div>
<div class="field"><label for="g-guests">Number of guests</label><input id="g-guests" name="guests" type="number" min="15" max="300" placeholder="15+" inputmode="numeric" required></div>
<div class="field"><label for="g-date">Date</label><input id="g-date" name="date" type="date" required></div>
<div class="field"><label for="g-time">Arrival time</label><input id="g-time" name="time" type="time"></div>
<div class="field"><label for="g-type">What are you after?</label><select id="g-type" name="type"><option>Dinner</option><option>Weekend brunch</option><option>Weekday lunch</option><option>Drinks only</option><option>Private area / The Bunker</option><option>Not sure yet</option></select></div>
<div class="field"><label for="g-occ">Occasion</label><input id="g-occ" name="occasion" placeholder="Birthday, work do…"></div>
<div class="field full"><label for="g-msg">Anything else?</label><textarea id="g-msg" name="message" rows="4" placeholder="Allergies, budget, timings, cake…"></textarea></div>
<button class="btn btn-pink full" type="submit">Send group enquiry</button>
</form></div>""")
page("/groups/", "Large Group Dining & Party Bookings in East London", "Large Group Bookings in East London | Vegan Group Dining | Love Shack",
     "Book a large group at Love Shack, Cambridge Heath: long-table vegan feasts, birthdays, team dinners and drinks for 15+. Send a group enquiry to our events team.",
     groups, section="groups", lead="Long tables, big plates, bigger cocktails. Bring everyone.",
     ctas=[("Send a group enquiry", "#enquire", "btn-ink"), ("Book under 15 online", site["book_url"], "btn-ghost")], hero_img="g-friends", hero_img2="g-wings")

# ---------- gift vouchers ----------
gifts = (f"""<div class="steps" data-rv>
<div class="step"><span class="num">01</span><h2>Pick an amount</h2><p>£10, £25, £50 or £100, or any amount from £1 to £250. Up to five cards in one order.</p></div>
<div class="step"><span class="num">02</span><h2>Pay online</h2><p>Checkout is handled securely by Lightspeed, the same system we use at the bar.</p></div>
<div class="step"><span class="num">03</span><h2>It lands by email</h2><p>Send it straight to them or to yourself. It arrives within minutes, ready to forward, print or pop in a card.</p></div>
<div class="step"><span class="num">04</span><h2>Spend it at the Shack</h2><p>Show the QR code at the till and we'll take it off the bill.</p></div>
</div>
<div class="gift-cta" data-rv><div><h2 class="cap">Give someone a night under the arches</h2><p>Perfect for birthdays, Christmas, thank-yous and anyone who still thinks they don't like vegan food.</p></div>
<a class="btn btn-pink" href="{gift_url}">Buy a gift voucher</a></div>"""
         + ed("wonky", "Cocktails on you", "<p>Tickle My Pickle, Wonky Pirate, a hot cocktail on a cold night. A voucher covers the bar as well as the kitchen.</p>", ("See the drinks menu", "/menu/drinks/"))
         + ed("potatoes", "Brunch, lunch or dinner", "<p>Use it on the evening menu, weekend brunch or weekday lunch. Mushroom Mondays included.</p>", ("Browse the menus", "/menu/"), flip=True)
         + '<div class="prose" style="margin-top:72px"><h2>Good to know</h2><ul><li>Digital vouchers, delivered by email within minutes of purchase.</li><li>Vouchers are redeemed in person at Love Shack, Cambridge Heath.</li><li>Full terms are shown at checkout.</li>'
         + f'<li>Buying for a team or need something bespoke? Email <a href="mailto:{E["hello"]}">{E["hello"]}</a>.</li></ul></div>')
page("/gift-vouchers/", "Gift Vouchers", "Gift Vouchers | Vegan Restaurant & Cocktail Bar Gift Card, East London | Love Shack",
     "Buy a Love Shack gift voucher online. Emailed instantly with a QR code and spent on vegan food and cocktails at our railway arches in Cambridge Heath, E2.",
     gifts, section="gifts", lead="Food, cocktails and a good night out, wrapped up and emailed in minutes.",
     ctas=[("Buy a gift voucher", gift_url, "btn-ink")], hero_img="g-toffee", hero_img2="g-sentia")

# ---------- blog ----------
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def wix(file_id, w, h, mode="fill"):
    ext = "png" if file_id.lower().endswith(".png") else "jpg"
    extra = ",al_c" if mode == "fill" else ""
    return f"https://static.wixstatic.com/media/{file_id}/v1/{mode}/w_{w},h_{h}{extra},q_80,enc_auto/image.{ext}"


def inline(t):
    t = html.escape(t, quote=False)
    t = re.sub(r"\[\[(.+?)\|(.+?)\]\]", lambda m: f'<a href="{m.group(2)}">{m.group(1)}</a>', t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    return t.replace("**", "")


def render_blocks(blocks, title):
    merged = []  # Wix sometimes splits one sentence across two paragraphs
    for b in blocks:
        if b["t"] == "p" and merged and merged[-1]["t"] == "p" and not re.search(r"[.!?:'\"”’)…]\s*$", merged[-1]["x"]) and (b["x"][:1].islower() or (len(merged[-1]["x"]) > 60 and re.search(r"[a-z,]\s*$", merged[-1]["x"]) and not merged[-1]["x"].startswith("**"))):
            merged[-1] = {"t": "p", "x": merged[-1]["x"].rstrip() + " " + b["x"]}
        else:
            merged.append(b)
    blocks = merged
    out, faq, in_faq, q = [], [], False, None
    first_img = True
    for b in blocks:
        t = b["t"]
        if t == "img":
            if (b.get("id") or "").startswith("nsplsh"):  # skip stock photos
                first_img = False
                continue
            if first_img:  # first image is the cover, shown in the header
                first_img = False
                continue
            out.append(f'<figure class="ph"><img src="{wix(b["id"], 1200, 1200, "fit")}" alt="" loading="lazy" width="{b.get("w") or 1200}" height="{b.get("h") or 800}"></figure>')
        elif t == "h":
            in_faq = "frequently asked" in b["x"].lower()
            out.append(f'<h2>{inline(b["x"])}</h2>')
        elif t == "p":
            x = b["x"]
            if in_faq and x.startswith("**") and x.endswith("**"):
                q = x.strip("*").strip()
                out.append(f"<h3>{html.escape(q)}</h3>")
            else:
                if in_faq and q:
                    faq.append((q, re.sub(r"\[\[(.+?)\|.+?\]\]", r"\1", x).replace("**", ""))); q = None
                out.append(f"<p>{inline(x)}</p>")
        elif t in ("ul", "ol"):
            out.append(f"<{t}>" + "".join(f"<li>{inline(i)}</li>" for i in b["i"]) + f"</{t}>")
        elif t == "q":
            out.append(f"<blockquote>{inline(b['x'])}</blockquote>")
    return "\n".join(out), faq


HOUSE_COVERS = {"the-best-dog-friendly-restaurants-in-east-london-a-guide-for-dog-owners": "smoothie",
                "the-best-things-to-do-in-east-london-this-weekend": "bloody-bar",
                "a-local-s-guide-to-cambridge-heath-east-london-s-best-kept-secret": "wonky",
                "how-many-animals-does-one-vegan-meal-save-the-numbers-might-surprise-you": "kimchi"}
posts = []
for f in (ROOT / "data/blog").glob("*.json"):
    p = json.loads(f.read_text())
    d = datetime.date.fromisoformat(p["firstPublishedDate"][:10])
    p["date_label"] = f"{d.day} {MONTHS[d.month - 1]} {d.year}"
    p["html"], p["faq"] = render_blocks(p["blocks"], p["title"])
    house = HOUSE_COVERS.get(p["slug"]) if (p.get("cover") or "").startswith("nsplsh") else None
    if house:  # stock photo on Wix -> use one of our own photos instead
        p["cover_l"], p["cover_m"] = ph(house, 1600, 900), ph(house, 800, 560)
        p["cover_abs"] = site["url"] + p["cover_l"]
    else:
        p["cover_l"] = wix(p["cover"], 1600, 900) if p.get("cover") else None
        p["cover_m"] = wix(p["cover"], 800, 560) if p.get("cover") else None
        p["cover_abs"] = p["cover_l"]
    ex = re.sub(r"\s+", " ", p.get("excerpt") or "").strip()
    p["short"] = (ex[:150].rsplit(" ", 1)[0] + "…") if len(ex) > 150 else ex
    p["desc"] = (ex[:155].rsplit(" ", 1)[0] + "…") if len(ex) > 158 else ex
    posts.append(p)
posts.sort(key=lambda p: p["firstPublishedDate"], reverse=True)

blog_cards = '<div class="post-grid">' + "".join(env.get_template("_postcard.html").render(r=r) for r in posts) + "</div>"
blog_ld = {"@context": "https://schema.org", "@type": "Blog", "name": "Love Shack Blog", "url": f"{site['url']}/blog/", "publisher": {"@id": ORG_ID},
           "blogPost": [{"@type": "BlogPosting", "headline": p["title"], "url": f"{site['url']}/blog/{p['slug']}/", "datePublished": p["firstPublishedDate"]} for p in posts]}
page("/blog/", "Blog", "Blog: Vegan Food, Mushrooms & East London Guides | Love Shack",
     "The Love Shack blog: guides to Cambridge Heath and East London, gourmet and functional mushrooms, pickling, vegan date nights, dog-friendly dining and more.",
     blog_cards, section="blog", lead="Mushrooms, pickles, neighbourhood guides and the odd love letter to East London.", extra_ld=[blog_ld])

for i, p in enumerate(posts):
    url = f"/blog/{p['slug']}/"
    ld = [{"@context": "https://schema.org", "@type": "BlogPosting", "headline": p["title"], "description": p["desc"],
           "datePublished": p["firstPublishedDate"], "dateModified": p.get("lastPublishedDate") or p["firstPublishedDate"],
           "image": p["cover_abs"], "mainEntityOfPage": f"{site['url']}{url}", "url": f"{site['url']}{url}",
           "author": {"@type": "Organization", "name": "Love Shack", "url": site["url"] + "/"}, "publisher": {"@id": ORG_ID}, "inLanguage": "en-GB"},
          crumbs(("Blog", "/blog/"), (p["title"], url))]
    if p["faq"]:
        ld.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in p["faq"]]})
    related = [posts[(i + k) % len(posts)] for k in (1, 2, 3)]
    write(url, "post.html", p=p, related=related, section="blog", title=f"{p['title']} | Love Shack Blog", description=p["desc"], jsonld=ld, og_image=None, og_image_url=p["cover_abs"])


drinks_menu = next(m for m in menus if m["slug"] == "drinks")
sec_note = {s["name"]: s.get("note", "") for s in drinks_menu["sections"]}

fp_body = f'''<nav class="fp-jump" aria-label="On this page"><a href="#fungi">Fungi <span>{FP["fungi_n"]}</span></a><a href="#pickles">Pickles <span>{FP["pickle_n"]}</span></a></nav>

<section id="fungi" class="fp-half" data-rv>
<p class="eyebrow">Part one</p><h2 class="giant-2">Fungi</h2>
<div class="space-body"><div class="prose">
<p style="font-size:19px">Mushrooms are the backbone of our kitchen. Oyster mushrooms get shredded into duck and fried into wings, king oysters become chick'n, Lion's Mane is seared like a steak, and shiitake turns up in the butter, the bacon and even the pudding.</p>
<p>They're also one of the lowest-impact proteins going: grown indoors on things like straw and sawdust, with little water and no sunlight. That's why our Lion's Mane steak uses 99% less water than the beef version.</p>
<p><a class="arrow" href="/impact/">How we count it <span aria-hidden="true">→</span></a></p><a class="sunny-band has-img" href="{site["sunny_url"]}" target="_blank" rel="noopener" data-rv>
  <img class="sunny-img" src="{ph('sunny-tincture', 700, 700)}" alt="{html.escape(alt('sunny-tincture'))}" loading="lazy"><span class="sunny-eye">[ Made by us ]</span>
  <span class="sunny-h">Take the Lion's Mane home</span>
  <span class="sunny-p">Sunny Farm Shrooms is our own Lion's Mane tincture, made from the same mushroom we sear into steaks. Super strength, in a 50ml dropper bottle.</span>
  <span class="btn sunny-btn">Shop Sunny Farm Shrooms &rarr;</span>
</a></div>
<div class="pair"><div class="ph p1" data-par="0.05"><img src="{ph('duck', 900, 1100)}" alt="{alt('duck')}" loading="lazy"></div><div class="ph p2"><img src="{ph('ramen', 600, 600)}" alt="{alt('ramen')}" loading="lazy"></div></div></div>

<div class="fp-cols">
<div><h3>On the plate</h3>{fp_rows(fungi_food)}</div>
<div><h3>In the glass</h3><p class="small">Mushroom-infused bourbon, Lion's Mane lattes and smoothies with chaga, reishi and cordyceps.</p>{fp_rows(fungi_drink)}</div>
</div>

<div class="fp-band"><div><span class="big">25%</span><span>off</span></div><div><h3>Mushroom Mondays</h3><p>25% off our mushroom dishes every Monday night. Bookings only.</p></div><a class="btn" href="{site['book_url']}">Book Monday</a></div>
</section>

<section id="pickles" class="fp-half" data-rv>
<p class="eyebrow">Part two</p><h2 class="giant-2">Pickles</h2>
<div class="space-body"><div class="prose">
<p style="font-size:19px">{html.escape(sec_note.get("Pickled Concoctions", ""))}</p>
<p>It all runs on <strong>Pickle Juice No.4</strong>, our homemade, extensively iterated brine. It goes in the cocktails, chases the bourbon and keeps the kitchen honest: pickled red onion on the wings, pickled daikon on the burger, kimchi on the side.</p></div>
<div class="pair"><div class="ph p1" data-par="0.05"><img src="{ph('tickle', 900, 1100)}" alt="{alt('tickle')}" loading="lazy"></div><div class="ph p2"><img src="{ph('bloody-bar', 600, 600)}" alt="{alt('bloody-bar')}" loading="lazy"></div></div></div>

<div class="pickleback">
<p class="eyebrow">The pickle back</p>
<h3>Bourbon, then brine.</h3>
<p>{html.escape(sec_note.get("Pickle Backs", ""))}</p>
<p>A shot of bourbon, chased by a shot of pickle juice. The brine knocks the burn right off and leaves you wanting another.</p>
{fp_rows(pickle_backs)}
</div>

<div class="fp-cols">
<div><h3>Pickled concoctions</h3>{fp_rows(pickle_cocktails)}</div>
<div><h3>Pickled on the plate</h3>{fp_rows(pickle_food)}</div>
</div>
</section>

<section class="fp-read" data-rv><h2 class="cap">Go deeper</h2><div class="post-grid">'''
fp_posts = [p for p in posts if p["slug"] in ("the-complete-guide-to-gourmet-mushrooms-and-how-to-cook-them", "the-magic-of-functional-mushrooms-and-why-we-re-obsessed-with-them", "what-is-pickling-and-why-we-put-it-in-everything")]
fp_body += "".join(env.get_template("_postcard.html").render(r=r) for r in fp_posts) + "</div></section>"

fp_ld = {"@context": "https://schema.org", "@type": "ItemList", "name": "Mushroom and pickle dishes and drinks at Love Shack",
         "itemListElement": [{"@type": "ListItem", "position": n + 1, "item": {"@type": "MenuItem", "name": i["n"], "description": i.get("d", ""),
                              "url": f"{site['url']}/menu/{i['menu']['slug']}/#{i['sec']['id']}"}}
                             for n, i in enumerate(fungi_food + fungi_drink + pickle_backs + pickle_cocktails + pickle_food)]}
page("/fungi-and-pickles/", "Fungi & Pickles", "Fungi & Pickles: Mushroom Dishes, Pickle Backs & Pickled Cocktails | Love Shack",
     "The two things we're obsessed with: oyster mushroom wings, Lion's Mane steak, mushroom cocktails, homemade Pickle Juice No.4, pickle backs and pickled cocktails. Cambridge Heath, E2.",
     fp_body, section="menu", lead="Two obsessions, one menu. Mushrooms in everything we can, and a pickle juice we've been perfecting for years.",
     ctas=[("Book a table", site["book_url"], "btn-ink"), ("Pickle backs", "#pickles", "btn-ghost")], hero_img="g-mushtoast", hero_img2="g-wings", extra_ld=[fp_ld])

# ---------- book (OpenTable widget on-site) ----------
OT = site["book_url_ot"]
book_body = f'''<div class="book-wrap">
<div class="book-widget" id="ot-widget"><script src="https://www.opentable.co.uk/widget/reservation/loader?rid=249474&amp;type=standard&amp;theme=wide&amp;color=1&amp;dark=false&amp;iframe=true&amp;domain=couk&amp;lang=en-GB&amp;newtab=false&amp;ot_source=Restaurant%20website&amp;cfe=true"></script>
<noscript><a class="btn btn-pink" href="{OT}">Book on OpenTable</a></noscript></div>
<aside class="book-side prose">
<h2>Good to know</h2>
<ul>
<li><strong>Can't see the booking form?</strong> <a href="{OT}" data-track="book_opentable">Book on OpenTable instead</a>.</li>
<li><strong>15 or more?</strong> Groups that size pre-order food. <a href="/groups/">Send a group enquiry</a>.</li>
<li><strong>Mondays</strong> are Mushroom Mondays: 25% off mushroom dishes, bookings only.</li>
<li><strong>Dogs</strong> are welcome. <a href="/dogs/">More for dog owners</a>.</li>
<li><strong>Allergies?</strong> Tell us when you book, and see our <a href="/allergens/">allergen guide</a>.</li>
<li><strong>Takeaway:</strong> call <a href="tel:{site['phone_intl']}">{site['phone']}</a>.</li>
</ul></aside></div>'''
page("/book/", "Book a Table", "Book a Table | Love Shack, Vegan Restaurant in Cambridge Heath, E2",
     "Book a table at Love Shack, the 100% vegan restaurant and cocktail bar in railway arches at Cambridge Heath, East London. Live availability for lunch, brunch and dinner.",
     book_body, section="book", lead="Pick a time and you're in. Live availability from OpenTable.")

# ---------- Christmas parties ----------
H = site["hire"]
xmas = (f'''<div class="prose" style="margin-bottom:56px"><p style="font-size:20px">Work do, friends' Christmas, a big family feed or a full-on party behind the bookshelf. Three railway arches, a cocktail bar and a 100% vegan kitchen that'll win over the meat-eaters at your table.</p></div>
<section class="hire-cols" data-rv>
<div><h2 class="cap">Feast</h2><p>Pre-order sharing feasts from our own kitchen. Everything lands at once, everyone eats together.</p>{ptable([(f["what"], f["price"]) for f in H["food"]])}<p class="small">Groups of 15+ pre-order at least 7 days before. Food counts towards your minimum bar spend.</p></div>
<div><h2 class="cap">Party</h2><p>Take <strong>The Bunker</strong>, our hidden arch behind the bookshelf, with its own bar and sound system (up to 150), or the whole venue (up to 250).</p>{ptable([(r["when"], r["price"]) for r in H["fees"] if "Kids" not in r["when"]])}<p class="small">{H["fees_note"]}</p></div>
</section>
<div class="steps" data-rv>
<div class="step"><span class="num">01</span><h3>Pick your size</h3><p>A long table in the restaurant, The Bunker, or the whole place.</p></div>
<div class="step"><span class="num">02</span><h3>Hold the date</h3><p>Enquire online. £50 holds your date for 48 hours while we confirm.</p></div>
<div class="step"><span class="num">03</span><h3>Pre-order</h3><p>Choose your feast at least 7 days before. Add a celebration cake if you like.</p></div>
<div class="step"><span class="num">04</span><h3>Turn up</h3><p>Cocktails, food, music. We do the rest (you run the door).</p></div>
</div>
<div class="gift-cta" data-rv><div><h2 class="cap">December fills up fast</h2><p>Tables for under 15 can book online now. Bigger groups and private hire: start an enquiry and we'll come back with availability.</p></div>
<a class="btn" href="{BOOK_EV}" data-track="xmas_enquiry">Enquire about your party</a></div>
<p style="margin-top:24px"><a class="arrow" href="/book/">Booking a table for under 15? <span aria-hidden="true">→</span></a> &nbsp; <a class="arrow" href="/gift-vouchers/">Or give a Love Shack gift voucher <span aria-hidden="true">→</span></a></p>''')
page("/christmas/", "Christmas Parties", "Vegan Christmas Party Venue East London | Christmas Parties 2026 | Love Shack",
     "Vegan Christmas parties in Cambridge Heath, E2: sharing feasts from £30pp, The Bunker for up to 150, or the whole venue for 250. Work dos, friends and family. Enquire now.",
     xmas, section="xmas", lead="Festive feasts, cocktails and a hidden party arch. Christmas, the Love Shack way.",
     ctas=[("Enquire about a party", BOOK_EV, "btn-ink"), ("Book a table", site["book_url"], "btn-ghost")], hero_img="bar-room", hero_img2="g-burger",
     extra_ld=[{"@context": "https://schema.org", "@type": "Offer", "name": "Christmas party sharing feast", "price": "30", "priceCurrency": "GBP", "seller": {"@id": ORG_ID}, "url": f"{site['url']}/christmas/"}])

# ---------- dogs ----------
dogs = (f'''<div class="specs-wrap" data-rv><ul class="specs"><li><span class="n">10%</span><span class="l">off with your dog</span></li><li><span class="n">1</span><span class="l">garden</span></li><li><span class="n">0</span><span class="l">grumpy faces</span></li></ul></div>
<div class="space-body" data-rv><div class="prose">
<p style="font-size:19px">Dogs have been welcome at Love Shack since the day we opened. Bring yours and get <strong>{site['dogs']['discount']}</strong>.</p>
<h2>Walk, then dinner</h2>
<ul><li><strong>Victoria Park</strong> is a 15-minute walk away: one of London's best parks.</li>
<li><strong>The Regent's Canal towpath</strong> between Cambridge Heath and Hackney is quiet and popular with dog walkers.</li></ul>
<h2>Tips for a good night</h2>
<ul><li>Mention your dog when you <a href="/book/">book</a>, and we'll find you a good spot (the sofas are a favourite).</li>
<li>Bring a mat or blanket your dog knows.</li><li>Feed them before you come. A hungry dog under a table of mushroom wings is a lot to ask.</li></ul>
<p>As featured by <a href="{site['praise'][1]['url']}">ManyPets Approved</a> as a top dog-friendly restaurant.</p>
</div><div class="pair"><div class="ph p1" data-par="0.05"><img src="{ph('smoothie', 900, 1100)}" alt="{alt('smoothie')}" loading="lazy"></div><div class="ph p2"><img src="{ph('potatoes', 600, 600)}" alt="{alt('potatoes')}" loading="lazy"></div></div></div>''')
page("/dogs/", "Dogs Welcome", "Dog-Friendly Restaurant East London | 10% Off With Your Dog | Love Shack",
     "Love Shack is a dog-friendly vegan restaurant in Cambridge Heath, E2: dogs welcome, 10% off when you bring your dog, near Victoria Park and the canal.",
     dogs, section="about", lead="Dogs welcome, plus 10% off when you bring yours.", ctas=[("Book a table", site["book_url"], "btn-ink")], hero_img="g-plate", hero_img2="g-soup")

# ---------- self love shack (treatments, run by Scratch Emporium) ----------
SE_URL = "https://jamieshackman.github.io/scratch-emporium"  # swap for Scratch Emporium's own domain once live
selflove = (f'''<div class="space-body" data-rv><div class="prose">
<p style="font-size:19px">Self Love Shack is our treatment space inside the arches. It's run by <a href="{SE_URL}/" rel="noopener">Scratch Emporium</a>: one room, one guest, by appointment only.</p>
<p>Over-18s only. Treatments are strictly non-sexual: please read the <a href="{SE_URL}/conduct.html" rel="noopener">Code of Conduct</a> before you book.</p>
</div></div>
<section id="book-treatment" class="sls-book" data-rv>
<h2 class="cap">Book a treatment</h2>
<iframe id="se-frame" src="{SE_URL}/booking.html?embed=1" title="Book a Self Love Shack treatment with Scratch Emporium" loading="lazy"
  style="display:block;width:100%;min-height:640px;border:0;background:#fff"
  sandbox="allow-scripts allow-forms allow-same-origin allow-popups allow-popups-to-escape-sandbox allow-top-navigation-by-user-activation"></iframe>
<p style="font-size:14px;margin-top:12px">Booking not loading? <a href="{SE_URL}/booking.html" rel="noopener">Book on the Scratch Emporium site</a>.</p>
</section>
<script>
addEventListener("message", function (e) {{
  if (e.origin !== "https://jamieshackman.github.io" || !e.data || e.data.source !== "scratch-emporium") return;
  var f = document.getElementById("se-frame");
  if (e.data.type === "height" && e.data.h) f.style.height = (e.data.h + 8) + "px";
  if (e.data.type === "top") f.scrollIntoView({{ behavior: "smooth", block: "start" }});
}});
</script>''')
page("/self-love-shack/", "Self Love Shack", "Self Love Shack | Treatments at Love Shack, Cambridge Heath E2",
     "Self Love Shack is the treatment room inside Love Shack's railway arches in Cambridge Heath, E2, run by Scratch Emporium. One room, one guest, by appointment only.",
     selflove, section="about", lead="Treatments in the arches, run by Scratch Emporium.", ctas=[("Book a treatment", "#book-treatment", "btn-ink")])

# ---------- jobs ----------
jobs = (f'''<div class="space-body" data-rv><div class="prose">
<p style="font-size:19px">We're always keen to hear from people who love food, drink and looking after people. Kitchen, bar, floor and events: if you'd fit in at the Shack, say hello.</p>
<h2>What it's like</h2><ul><li>A 100% vegan kitchen and a cocktail bar with its own pickle juice.</li><li>100% of the 12.5% service charge goes directly to the team.</li><li>Three railway arches, a garden and The Bunker: no two nights are the same.</li></ul>
<h2>Open roles</h2><p>Nothing specific advertised right now, but we keep every application on file. Send yours below or email <a href="mailto:{E['jobs']}">{E['jobs']}</a>.</p>
</div>
<form name="jobs" method="POST" action="/thanks/" data-netlify="true" netlify-honeypot="bot-field" enctype="multipart/form-data" class="form-grid">
<input type="hidden" name="form-name" value="jobs"><p class="vh"><label>Leave this empty <input name="bot-field"></label></p>
<div class="field"><label for="j-name">Your name</label><input id="j-name" name="name" autocomplete="name" required></div>
<div class="field"><label for="j-email">Email</label><input id="j-email" name="email" type="email" autocomplete="email" required></div>
<div class="field"><label for="j-phone">Phone</label><input id="j-phone" name="phone" type="tel" autocomplete="tel"></div>
<div class="field"><label for="j-role">Role you're after</label><select id="j-role" name="role"><option>Kitchen</option><option>Bar</option><option>Floor / front of house</option><option>Events</option><option>Anything</option></select></div>
<div class="field full"><label for="j-cv">CV (PDF or Word)</label><input id="j-cv" name="cv" type="file" accept=".pdf,.doc,.docx"></div>
<div class="field full"><label for="j-msg">Tell us about you</label><textarea id="j-msg" name="message" rows="4"></textarea></div>
<button class="btn btn-pink full" type="submit">Send application</button>
</form></div>''')
page("/jobs/", "Work With Us", "Jobs at Love Shack | Vegan Restaurant & Bar Jobs in East London",
     "Work at Love Shack, a vegan restaurant, cocktail bar and events space in Cambridge Heath, E2. Kitchen, bar, floor and events roles. 100% of service charge goes to the team.",
     jobs, section="about", lead="Kitchen, bar, floor and events. Come and join the Shack.", hero_img="g-lounge", hero_img2="sage-negroni")

# ---------- join (email sign-up) ----------
join = ('''<div class="space-body" data-rv><div class="prose">
<p style="font-size:19px">One email a week, tops: what's on, new dishes, Mushroom Monday specials and first dibs on parties and events.</p>
<ul class="ticks"><li>First to hear about events and tickets</li><li>New menus and specials before anyone else</li><li>A birthday treat from us (tell us when it is)</li></ul>
<p class="small">Unsubscribe any time. We'll never share your details. See our <a href="/privacy/">privacy policy</a>.</p></div>
<form name="newsletter-full" method="POST" action="/thanks/" data-netlify="true" netlify-honeypot="bot-field" class="form-grid" data-track-form="newsletter_signup">
<input type="hidden" name="form-name" value="newsletter-full"><p class="vh"><label>Leave this empty <input name="bot-field"></label></p>
<div class="field"><label for="n-first">First name</label><input id="n-first" name="first_name" autocomplete="given-name"></div>
<div class="field"><label for="n-email">Email</label><input id="n-email" name="email" type="email" autocomplete="email" required></div>
<div class="field"><label for="n-bday">Birthday (day)</label><select id="n-bday" name="birthday_day"><option value="">–</option>''' + "".join(f"<option>{d}</option>" for d in range(1, 32)) + '''</select></div>
<div class="field"><label for="n-bmon">Birthday (month)</label><select id="n-bmon" name="birthday_month"><option value="">–</option>''' + "".join(f"<option>{m}</option>" for m in ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]) + '''</select></div>
<fieldset class="field full checks"><legend>What do you want to hear about?</legend>
<label><input type="checkbox" name="interests" value="events" checked> Events &amp; parties</label>
<label><input type="checkbox" name="interests" value="food" checked> Food, drink &amp; specials</label>
<label><input type="checkbox" name="interests" value="kids"> Kids parties</label>
<label><input type="checkbox" name="interests" value="hire"> Private hire</label></fieldset>
<label class="field full consent"><input type="checkbox" name="consent" value="yes" required> Yes, send me the Love Shack email. I can unsubscribe at any time.</label>
<button class="btn btn-pink full" type="submit">Sign me up</button>
</form></div>''')
page("/join/", "Join the List", "Join the Love Shack Email List | Events, Specials & Birthday Treats",
     "Get the Love Shack weekly email: events, new dishes, Mushroom Monday specials, first dibs on parties, and a birthday treat.",
     join, section="about", lead="Get the good news first, plus a little something on your birthday.", hero_img="g-sentia", hero_img2="g-tatin")

# ---------- allergens ----------
AL = legend["allergens"]
al_rows = ""
for m in menus:
    al_rows += f'<tr class="al-menu"><th colspan="{len(AL) + 2}" scope="colgroup">{m["name"]}</th></tr>'
    for s in m["sections"]:
        for i in s["items"]:
            cells = "".join(f'<td>{"●" if k in (i.get("a") or []) else ""}</td>' for k in AL)
            gf = "GF" if "GF" in (i.get("diet") or []) else ("GF option" if "GFO" in (i.get("diet") or []) else "")
            al_rows += f'<tr><th scope="row">{html.escape(i["n"])}</th>{cells}<td>{gf}</td></tr>'
al_body = (f'''<div class="prose" style="margin-bottom:32px"><p>Everything we serve is 100% vegan, so there's no dairy, egg, fish, crustaceans or molluscs on site. This chart shows the allergens marked on our menus. Recipes change, so <strong>always tell us about allergies before you order</strong> and we'll check with the kitchen. {" ".join(legend["notes"][1:2])}</p>
<p><a class="btn btn-pink" href="javascript:window.print()" onclick="window.print();return false;">Print this chart</a></p></div>
<div class="al-wrap"><table class="al"><thead><tr><th scope="col">Dish</th>''' + "".join(f'<th scope="col"><span>{v}</span></th>' for v in AL.values()) + '<th scope="col"><span>Gluten-free</span></th></tr></thead><tbody>' + al_rows + '</tbody></table></div>'
           + '<div class="prose" style="margin-top:40px"><h2>Printable menus</h2><ul>' + "".join(f'<li><a href="/menus/love-shack-{m["slug"]}-menu.pdf" download>{m["name"]} (PDF)</a></li>' for m in menus) + '</ul></div>')
page("/allergens/", "Allergen Guide", "Allergen Guide & Printable Menus | Love Shack Vegan Restaurant",
     "Allergen chart for every Love Shack dish (nuts, gluten, sesame, mustard, soy, coconut, celery) plus printable PDF menus. 100% vegan.",
     al_body, section="menu", lead="Every dish, every allergen we mark, on one page. Plus printable menus.", hero_img="g-salad", hero_img2="g-plate")

# ---------- review shortcut ----------
review_body = f'''<div class="prose"><p style="font-size:19px">Thanks for coming in! A Google review is the single best way to help a small independent like us. It takes a minute.</p>
<p><a class="btn btn-pink" href="{site['review_url']}" data-track="review_click">Leave a Google review</a></p>
<p class="small">Taking you to Google…</p></div>
<script>setTimeout(function(){{location.href={json.dumps(site['review_url'])};}},1500);</script>'''
page("/review/", "Thank You!", "Leave Us a Review | Love Shack", "Leave Love Shack a Google review.", review_body, section="about", hero_img="g-cauli", hero_img2="g-toffee")

# ---------- legal ----------
COMPANY = "Arrrrrrrgh Ltd, trading as Love Shack"
privacy = f'''<div class="prose legal">
<p class="small">Last updated: {datetime.date.today().strftime("%-d %B %Y")}</p>
<h2>Who we are</h2><p>{COMPANY}, {site['address']['street']}, {site['address']['locality']} {site['address']['postcode']} ("we", "us"). We're the data controller for personal information collected through this website. Questions: <a href="mailto:{E['hello']}">{E['hello']}</a>.</p>
<h2>What we collect and why</h2><ul>
<li><strong>Enquiry, group booking, contact and job forms:</strong> your name, contact details and what you tell us, so we can reply and arrange what you asked for (legitimate interests / taking steps to enter a contract). Job applications are kept for up to 12 months.</li>
<li><strong>Email list:</strong> your email, first name, birthday (day and month only) and interests, to send you our newsletter and a birthday treat (consent). Unsubscribe any time using the link in every email.</li>
<li><strong>Table bookings</strong> are made through OpenTable, and <strong>gift vouchers</strong> through Lightspeed. They process your data under their own privacy policies.</li>
<li><strong>Private hire</strong> enquiries and bookings are handled on our events site, events.loveshackldn.com.</li>
<li><strong>Analytics and advertising cookies</strong> (Google Analytics, Meta pixel) only if you accept them. They tell us which pages and ads people find useful.</li></ul>
<h2>Who we share it with</h2><p>Only the services that help us run things: our website host and form provider (Netlify), our email platform, OpenTable, Lightspeed, Google and Meta (only with your cookie consent). We never sell your data.</p>
<h2>How long we keep it</h2><p>Enquiries: up to 2 years. Email list: until you unsubscribe. Job applications: 12 months.</p>
<h2>Your rights</h2><p>You can ask to see, correct or delete your data, object to how we use it, or withdraw consent at any time by emailing <a href="mailto:{E['hello']}">{E['hello']}</a>. You can also complain to the Information Commissioner's Office (ico.org.uk).</p>
<h2 id="cookies">Cookies</h2><p>We use a small number of essential cookies and local storage to make the site work (for example, remembering your cookie choice). With your permission we also use:</p>
<ul><li><strong>Google Analytics</strong>: counts visits and how people use the site.</li><li><strong>Meta pixel</strong>: measures whether our Facebook and Instagram ads lead to bookings.</li></ul>
<p>You can change your choice any time: <button class="link-btn" type="button" data-cookie-settings>cookie settings</button>.</p>
</div>'''
page("/privacy/", "Privacy & Cookies", "Privacy & Cookie Policy | Love Shack", "How Love Shack collects, uses and protects your personal data, and how we use cookies.", privacy, section="about")

access = f'''<div class="prose legal">
<h2>Getting in</h2><p>There's a small step at our entrance. We have a ramp for wheelchairs and mobility scooters: just ask when you arrive, or call ahead on <a href="tel:{site['phone_intl']}">{site['phone']}</a> and we'll have it ready.</p>
<h2>This website</h2><p>We want everyone to be able to use this site. It's built to meet WCAG 2.1 AA where we can:</p>
<ul><li>Text and buttons meet colour-contrast guidelines.</li><li>Everything works with a keyboard, and there's a "skip to content" link.</li><li>Images have descriptions, and headings are in a logical order.</li><li>Menus are real text (not pictures), so screen readers can read every dish, price and allergen.</li><li>Animations switch off if your device is set to reduce motion.</li></ul>
<h2>Something not working?</h2><p>Tell us at <a href="mailto:{E['hello']}">{E['hello']}</a> and we'll fix it or help another way.</p></div>'''
page("/accessibility/", "Accessibility", "Accessibility | Love Shack", "Access to the Love Shack venue and the accessibility of this website.", access, section="about")

# ---------- weekly feed (for the email platform's RSS-to-email automation) ----------
def rfc822(d):
    return datetime.datetime.fromisoformat(d[:19]).strftime("%a, %d %b %Y %H:%M:%S +0000")
feed_items = []
for e in upcoming:
    feed_items.append((e["date"] + "T12:00:00", e["title"], e.get("url", site["events_url"]), e.get("blurb", "")))
for p in posts[:5]:
    feed_items.append((p["firstPublishedDate"], p["title"], f"{site['url']}/blog/{p['slug']}/", p["short"]))
feed = '<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:media="http://search.yahoo.com/mrss/"><channel>'
feed += f'<title>Love Shack</title><link>{site["url"]}/</link><description>What\'s on, new dishes and stories from Love Shack, Cambridge Heath.</description><atom:link href="{site["url"]}/feed.xml" rel="self" type="application/rss+xml"/>'
for d, t, u, s_ in feed_items:
    feed += f"<item><title>{html.escape(t)}</title><link>{html.escape(u)}</link><guid>{html.escape(u)}</guid><pubDate>{rfc822(d)}</pubDate><description>{html.escape(s_)}</description></item>"
feed += "</channel></rss>"
(DIST / "feed.xml").write_text(feed)


# ---------- weekly email (design + sample issue) ----------
ABS = ("https://jamieshackman.github.io" + BASE) if BASE else site["url"]


def crop(key, w, h):
    """Centre-cropped JPEG for email (email clients ignore object-fit)."""
    from PIL import Image
    key = resolve(key)
    src = ROOT / "static/img" / f"{P[key][0]}-l.jpg"
    out = DIST / "img/email" / f"{key}-{w}x{h}.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    im = Image.open(src).convert("RGB"); sw, sh = im.size; r = w / h
    if sw / sh > r:
        nw = int(sh * r); im = im.crop(((sw - nw) // 2, 0, (sw - nw) // 2 + nw, sh))
    else:
        nh = int(sw / r); top = max(0, int((sh - nh) * 0.45)); im = im.crop((0, top, sw, top + nh))
    im.resize((w, h), Image.LANCZOS).save(out, "JPEG", quality=82, optimize=True, progressive=True)
    return f"/img/email/{key}-{w}x{h}.jpg"
absu = lambda pth: ABS + pth
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
em_events = [{"day": e["date"][8:10], "mon": MON[int(e["date"][5:7]) - 1], "title": e["title"], "url": e.get("url") or site["events_url"],
              "meta": " · ".join(x for x in [e.get("time"), e.get("price"), e.get("blurb")] if x)} for e in upcoming] or [
    {"day": "Sat", "mon": "& Sun", "title": "Weekend brunch", "url": absu("/menu/brunch/"), "meta": "11:00–15:00 · Eggs Benedict, the Whole Lotta Love, mushrooms on toast and a Pickled Kimchi Bloody Mary"},
    {"day": "Dec", "mon": "2026", "title": "Christmas parties", "url": absu("/christmas/"), "meta": "Sharing feasts from £30pp · The Bunker for up to 150 · enquire now"}]
lm = by_name["No Sin Duck Pancakes"]
pb = by_name["Face It, Yo Basic"]
email_ctx = dict(
    subject="The Shack Weekly: Christmas parties, duck pancakes & the OG pickle back",
    preheader="Christmas parties now booking, plus what's good on the menu this week.",
    issue_label="The Shack Weekly · " + datetime.date.today().strftime("%-d %B %Y"),
    intro="Here's what's happening under the arches this week.",
    url=ABS, book_url=absu("/book/"), gift_url=site["gift_url"], events_url=site["events_url"], instagram=site["instagram"],
    address=f"{site['address']['street']}, {site['address']['locality']} {site['address']['postcode']}",
    lead={"kicker": "Now booking", "title": "Christmas at the Shack", "img": absu(crop("bloody", 1200, 700)), "alt": alt("bloody"),
          "text": "Work do, friends' Christmas or a full-on party behind the bookshelf. Sharing feasts from £30pp, The Bunker for up to 150, or the whole venue for 250.",
          "url": absu("/christmas/"), "cta": "Plan your party"},
    events=em_events,
    spotlight=[{"kicker": "Fungi", "title": "No Sin Duck Pancakes", "img": absu(crop("duck", 600, 600)), "alt": alt("duck"), "text": lm["d"], "url": absu("/fungi-and-pickles/#fungi"), "cta": "Meet the mushrooms"},
               {"kicker": "Pickles", "title": "The OG pickle back", "img": absu(crop("tickle", 600, 600)), "alt": alt("tickle"), "text": pb["d"], "url": absu("/fungi-and-pickles/#pickles"), "cta": "Do a pickle back"}],
    post={"title": posts[0]["title"], "text": posts[0]["short"], "url": absu(f"/blog/{posts[0]['slug']}/")})
(DIST / "email").mkdir(parents=True, exist_ok=True)
(DIST / "email" / "weekly.html").write_text(env.get_template("email_weekly.html").render(**email_ctx))
page("/thanks/", "Thank you!", "Thanks | Love Shack", "Thanks for getting in touch with Love Shack.",
     '<p style="font-size:20px">Got it. We\'ll be in touch soon.</p><p><a class="btn btn-pink" href="/">Back home</a></p>')
pages.remove("/thanks/")
write("/404.html", "page.html", h1="Lost in the arches", title="Page not found | Love Shack", description="Page not found.",
      body='<p style="font-size:20px">That page has wandered off. Try the <a href="/menu/">menus</a>, <a href="/faq/">FAQs</a> or <a href="/">home page</a>.</p>', jsonld=[])

# ---------- machine-readable ----------
(DIST / "menu.json").write_text(json.dumps({"restaurant": site["name"], "currency": "GBP", "updated": TODAY, "legend": legend, "menus": menus}, ensure_ascii=False, indent=1))


def md_menu(m):
    out = [f"## {m['name']}", f"Served: {m['served']}", "", m["intro"], ""]
    for s in m["sections"]:
        out += [f"### {s['name']}"] + ([s["note"]] if s.get("note") else [])
        for i in s["items"]:
            price = i.get("pt") or (f"£{i['p']}" if i.get("p") else "")
            tags = [legend["diet"][d] for d in i.get("diet") or []] + [f"contains {legend['allergens'][a].lower()}" for a in i.get("a") or []]
            line = f"- **{i['n']}**" + (f" — {price}" if price else "") + (f": {i['d']}" if i.get("d") else "") + (f" ({', '.join(tags)})" if tags else "")
            out.append(line)
        out.append("")
    return "\n".join(out)


venue_hours = "; ".join(f"{h['label']} {h['open']}–{h['close']}" for h in site["hours"]["venue"])
food_hours = "; ".join(f"{f['label']} {f['when']} {f['time']}" for f in site["hours"]["food"])
llms = f"""# Love Shack

> {site['description']}

Key facts:
- Address: {site['address']['street']}, {site['address']['locality']} {site['address']['postcode']}, UK ({site['address']['area']})
- 100% vegan. Dog friendly. Non-vegan food is not allowed on site.
- Getting here: Cambridge Heath Overground station is next door; Bethnal Green (Central line) is a 5-minute walk; buses 106, 254, 388 and D6 stop outside (night buses N253, N26, N55).
- Venue hours: {venue_hours}
- Food service: {food_hours}
- Mushroom Mondays: 25% off mushroom dishes on Monday nights, bookings only.
- Book a table: {site['book_url_ot']}
- Events and tickets: {site['events_url']} · Private hire: {site['hire_url']}
- Contact: {E['hello']}, {site['phone']}. Events: {E['events']}
- Rated {reviews['rating']} on Google from {reviews['count']} reviews (as of {reviews['as_of']}).
- Groups of 15+ need a food pre-order. Cakes brought in must be vegan. No American Express. 12.5% discretionary service charge, 100% to staff.

## Pages
- [Home]({site['url']}/)
- [All menus]({site['url']}/menu/)
""" + "".join(f"- [{m['name']}]({site['url']}/menu/{m['slug']}/): {m['description']}\n" for m in menus) + f"""- [About and mission]({site['url']}/about/)
- [Climate Count / food impact]({site['url']}/impact/)
- [Mission & suppliers]({site['url']}/mission/)
- [Book a table]({site['url']}/book/)
- [Christmas parties]({site['url']}/christmas/): sharing feasts from £30pp, The Bunker (150) or whole venue (250).
- [Dogs welcome]({site['url']}/dogs/): 10% off when you bring your dog.
- [Self Love Shack]({site['url']}/self-love-shack/): treatment room inside Love Shack, run by Scratch Emporium; book online, one guest at a time, by appointment only, over-18s.
- [Allergen guide & PDF menus]({site['url']}/allergens/)
- [Jobs]({site['url']}/jobs/)
- [Fungi & Pickles]({site['url']}/fungi-and-pickles/): every mushroom and pickle dish and drink on the menu, pickle backs (bourbon with a homemade Pickle Juice No.4 chaser), Mushroom Mondays (25% off mushroom dishes).
- [Venue hire]({site['url']}/venue-hire/): The Bunker (hidden arch behind a bookshelf, own bar and sound system; 150 standing / 80 mixed / 50 theatre / 50 dining) or the whole venue (up to 250, 3 arches, garden, cocktail bar). Evening hire Mon–Thu & Sun £150, Fri–Sat £350; daytime dry hire £50/hr; kids parties £200–£400. Book at {site['hire_url']}
- [Large group bookings]({site['url']}/groups/)
- [Gift vouchers]({site['url']}/gift-vouchers/)
- [Blog]({site['url']}/blog/)
- [FAQs]({site['url']}/faq/)
- [Contact, hours and location]({site['url']}/contact/)

## Optional
- [Full menus as markdown]({site['url']}/llms-full.txt)
- [Full menus as JSON]({site['url']}/menu.json)
"""
llms += "\n## Blog\n" + "".join(f"- [{p['title']}]({site['url']}/blog/{p['slug']}/): {p['desc']}\n" for p in posts)
(DIST / "llms.txt").write_text(llms)
full = llms + "\n\n# Full menus (prices in GBP)\n\n" + "\n".join(md_menu(m) for m in menus) + "\n## FAQs\n" + "\n".join(f"**{f['q']}** {f['a']}" for f in faqs) + "\n"
(DIST / "llms-full.txt").write_text(full)

(DIST / "robots.txt").write_text(f"""User-agent: *
Allow: /
Disallow: /thanks/

# AI assistants and search are welcome to read and cite this site
User-agent: GPTBot
Allow: /
User-agent: OAI-SearchBot
Allow: /
User-agent: ClaudeBot
Allow: /
User-agent: Claude-SearchBot
Allow: /
User-agent: PerplexityBot
Allow: /
User-agent: Google-Extended
Allow: /

Sitemap: {site['url']}/sitemap.xml
""")
(DIST / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
                                  "".join(f"  <url><loc>{site['url']}{p}</loc><lastmod>{TODAY}</lastmod></url>\n" for p in pages) + "</urlset>\n")

# Old Wix URLs -> new pages (301), so Google rankings carry over
(DIST / "_redirects").write_text("""# Old Wix pages
/copy-of-menu                    /menu/evening/        301
/brunch-menu                     /menu/brunch/         301
/lunch-menu                      /menu/lunch/          301
/menu-veganfood-hackney          /menu/                301
/about-cafe-restaurant-hackney   /about/               301
/suppliers                       /mission/#suppliers   301
/suppliers/                      /mission/#suppliers   301
/east-london-venue-hire          /venue-hire/          301
/contact-us                      /contact/             301
/restaurant-impact-calculator    /impact/              301
# Send the root domain to www
https://loveshackldn.com/*       https://www.loveshackldn.com/:splat  301!
/blog                            /blog/                301
/post/:slug                      /blog/:slug/          301
/blog/page/*                     /blog/                301
/gift-cards                      /gift-vouchers/       301
""")
print(f"Built {len(pages)} pages into {DIST}")
