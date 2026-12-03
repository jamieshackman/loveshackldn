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
M = json.loads((ROOT / "data/menus.json").read_text())
menus, legend = M["menus"], M["legend"]
faqs = json.loads((ROOT / "data/faqs.json").read_text())
reviews = json.loads((ROOT / "data/reviews.json").read_text())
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
ALL_PHOTOS = ["duck", "tickle", "potatoes", "bloody-bar", "kimchi", "wonky", "noodles", "brulee", "ramen", "bloody", "smoothie"]


def ph(key, w=900, h=900):
    key = ALIAS.get(key, key)
    return f"/img/{P[key][0]}-{'l' if max(w, h) > 950 else 'm'}.jpg"


def alt(key):
    return P[ALIAS.get(key, key)][1]


def collage(keys, cols=4):
    """Span classes so a 4-column (desktop) / 2-column (mobile) grid fills every row exactly."""
    n = len(keys)
    cls = [""] * n
    if n >= 3:
        cls[0] = "big"
    total = n + (3 if n >= 3 else 0)
    wide = (cols - total % cols) % cols
    order = list(range(3, n, 3)) + [j for j in range(1, n) if j % 3]
    for j in order:
        if not wide:
            break
        cls[j] = (cls[j] + " wide").strip(); wide -= 1
    if (n + (3 if n >= 3 else 0)) % 2:  # mobile: 2 columns, wides collapse to 1
        cls[-1] = (cls[-1] + " mwide").strip()
    return list(zip(keys, cls))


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
    "image": [site["url"] + ph(m["hero"], 1600, 1200) for m in menus],
    "logo": site["logo"], "servesCuisine": ["Vegan", "Plant-based", "Mushroom", "Cocktails"], "priceRange": "££",
    "acceptsReservations": site["book_url"],
    "hasMenu": [{"@type": "Menu", "name": m["name"], "url": f"{site['url']}/menu/{m['slug']}/"} for m in menus],
    "openingHoursSpecification": [{"@type": "OpeningHoursSpecification", "dayOfWeek": [DAYMAP[d] for d in h["days"]], "opens": h["open"], "closes": h["close"]} for h in site["hours"]["venue"]],
    "sameAs": [site["instagram"], site["facebook"]],
    "amenityFeature": [{"@type": "LocationFeatureSpecification", "name": "Dog friendly", "value": True},
                       {"@type": "LocationFeatureSpecification", "name": "100% vegan", "value": True}],
    "potentialAction": {"@type": "ReserveAction", "target": {"@type": "EntryPoint", "urlTemplate": site["book_url"], "actionPlatform": ["http://schema.org/DesktopWebPlatform", "http://schema.org/MobileWebPlatform"]}, "result": {"@type": "FoodEstablishmentReservation", "name": "Table booking"}},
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
chat_data = {"faq": faqs, "dishes": dishes, "book": site["book_url"], "hire": site["hire_url"], "events": site["events_url"],
             "maps": site["maps_url"], "base": BASE, "email": site["emails"]["hello"], "phone": site["phone"],
             "hours": [{"label": venue_by_day[d]["label"], "open": venue_by_day[d]["open"], "close": venue_by_day[d]["close"]} for d in DAYS]}
env.globals["chat_data"] = chat_data
env.filters["money"] = money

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
                    f'<span class="fp-p">{price}</span><span class="fp-d">{html.escape(i.get("d", ""))}</span>'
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
        text = re.sub(r'(href|src|action)="/(?!/)', lambda m: f'{m.group(1)}="{BASE}/', text)
    if PREVIEW:
        text = text.replace('<meta name="robots" content="index, follow, max-image-preview:large">', '<meta name="robots" content="noindex, nofollow">')
    out.write_text(text)
    if not path.endswith(".html"):
        pages.append(path)


SECOND = {"wonky": "bloody", "bloody-bar": "tickle", "potatoes": "kimchi", "kimchi": "noodles", "tickle": "wonky", "brulee": "smoothie", "duck": "potatoes", "noodles": "ramen", "ramen": "brulee", "bloody": "potatoes", "smoothie": "duck"}
PHOTOS_8 = ["wonky", "potatoes", "bloody", "noodles", "brulee", "tickle", "ramen", "smoothie"]
PHOTOS_6 = ["duck", "kimchi", "bloody-bar", "brulee", "tickle", "potatoes"]


def page(path, h1, title, description, body, section=None, lead=None, ctas=None, extra_ld=None, hero_img=None, strip=None, hero_img2=None):
    ld = [crumbs((h1, path))] + (extra_ld or [])
    write(path, "page.html", h1=h1, title=title, description=description, body=body, section=section, lead=lead, ctas=ctas, jsonld=ld, hero_img=hero_img, hero_img2=hero_img2 or SECOND.get(hero_img), strip=strip, og_image=hero_img)


if DIST.exists():
    shutil.rmtree(DIST)
shutil.copytree(ROOT / "static", DIST)

# ---------- home ----------
by_name = {i["n"]: i for m in menus for s in m["sections"] for i in s["items"]}
faves = [by_name[n] for n in ["No Sin Duck Pancakes", "Papas Arrugadas (Canarian Potatoes)", "Tickle My Pickle", "Wonky Pirate"]]
website_ld = {"@context": "https://schema.org", "@type": "WebSite", "name": "Love Shack", "url": site["url"] + "/", "publisher": {"@id": ORG_ID}}
write("/", "home.html", title="Love Shack | Vegan Restaurant & Cocktail Bar, Cambridge Heath, East London",
      description="100% vegan restaurant, cocktail bar and events space in railway arches at Cambridge Heath, E2. Mushroom wings, weekend brunch, pickle backs and Mushroom Mondays. Book a table.",
      faves=faves, faqs=faqs, reviews=reviews, jsonld=[restaurant, website_ld])

# ---------- menus ----------
hub = "".join(
    f'<a class="card-link" href="/menu/{m["slug"]}/"><div class="ph" style="height:380px"><img src="{ph(m["hero"], 600, 760)}" alt="{html.escape(alt(m["hero"]))}" loading="lazy"></div>'
    f'<h2 class="cap">{m["name"]}</h2><p class="sub" style="margin:4px 0 0">{m["served"]}</p><p style="margin:8px 0 0">{html.escape(m["description"])}</p></a>'
    for m in menus)
page("/menu/", "Food & Drink", "Vegan Menus: Dinner, Brunch, Lunch & Cocktails | Love Shack",
     "All Love Shack menus in one place: vegan evening menu, weekend brunch, Sri Lankan weekday lunch, cocktails and drinks. Cambridge Heath, East London.",
     f'<div class="grid">{hub}</div><a class="fp-strip" href="/fungi-and-pickles/"><span>Fungi &amp; Pickles</span><span>Every mushroom and pickle dish, drink and pickle back in one place →</span></a><p style="margin-top:48px;max-width:720px">Everything we serve is 100% vegan. Dishes are labelled for gluten, nuts, soy, sesame, mustard and coconut, and you can filter each menu. Please tell us about any allergies before you order.</p>',
     section="menu", lead="Fungi-fanatical food, pickled concoctions and cocktails, all 100% vegan.", ctas=[("Book a table", site["book_url"], "btn-ink")], hero_img="tacos", strip=PHOTOS_8)
for m in menus:
    write(f"/menu/{m['slug']}/", "menu.html", m=m, section="menu", og_image=m["hero"],
          title=f"{m['title']} | Love Shack, Cambridge Heath E2", description=m["description"],
          jsonld=[menu_ld(m), crumbs(("Menus", "/menu/"), (m["short"], f"/menu/{m['slug']}/"))])

# ---------- content pages ----------
about = f"""<div class="split"><div class="prose">
<p>Love Shack is a vegan restaurant, cocktail bar and events space in three exposed-brick Victorian railway arches at Cambridge Heath, between Bethnal Green and Hackney. The name is a playful nod to the B-52's (only partly intentional, honest).</p>
<p>We wanted to build a place of peace, love and community for everyone, vegan or not, where chefs, baristas and mixologists could make really good things and where the events could range from mushroom talks to raves.</p>
<h2>A pop-up that stayed up</h2>
<p>When we found it, the building was a former car garage: an empty shell with dangerous electrics and a hole in the kitchen floor. We sold most of what we owned to fund it, opened as a pop-up, and never left.</p>
<p>Protecting animals and the environment sits at the centre of everything we do. We reuse, repurpose and recycle wherever we can, and we work with small, local suppliers who share our values.</p>
<h2 id="mission">Our mission</h2>
<p style="font:24px/1.4 var(--groove)">"Love Shack is here to connect individuals &amp; communities, to fight social injustices and raise awareness around environmental issues through the promotion of veganism to the average Joe via incredible food, drinks &amp; events."</p>
<p>Day to day, that means excellent hospitality, building a sustainable community and culture, and inspiring people to live in harmony with themselves, each other and the planet.</p>
<h2>Fungi fanatics</h2>
<p>We're obsessed with mushrooms. Oyster mushrooms become crispy wings and chick'n burgers, Lion's Mane becomes a steak, and functional mushrooms like chaga, cordyceps and reishi end up in our lattes, smoothies and even our bourbon.</p>
<h2>Want to get involved?</h2>
<p>We're always open to conversations with people who want to invest in or partner with Love Shack. Email <a href="mailto:{site['emails']['hello']}">{site['emails']['hello']}</a>.</p>
<p style="margin-top:32px;display:flex;flex-wrap:wrap;gap:12px"><a class="btn btn-pink" href="{site['book_url']}">Book a table</a><a class="btn btn-ghost" href="/suppliers/">Meet our suppliers</a></p>
</div><div class="side-photos"><div class="arch"><img src="{ph('rum', 840, 920)}" alt="{alt('rum')}" loading="lazy"></div><div class="ph"><img src="{ph('tacos', 840, 520)}" alt="{alt('tacos')}" loading="lazy"></div></div></div>"""
page("/about/", "About Love Shack", "About Love Shack | Vegan Restaurant in Railway Arches, Hackney & Bethnal Green",
     "The story of Love Shack: a former car garage in Cambridge Heath turned into a 100% vegan restaurant, cocktail bar and events space. Our mission and values.",
     about, section="about", lead="A former car garage turned fungi-fanatical vegan restaurant, cocktail bar and events space.", hero_img="cocktail", strip=PHOTOS_8)

cc_rows = "".join(f'<div style="background:#fff;padding:24px;border:2px solid var(--ink)"><h3 style="font-size:22px;margin:0 0 6px">{c["label"]}</h3><p style="margin:0">{c["text"]}</p></div>' for c in legend["climate"]["icons"])
impact = f"""<div class="prose"><p style="font-size:20px">{legend['climate']['intro']}</p>
<p>We're here to show you how good vegan food can be. We also want to be transparent about how small changes in what we eat can make a big difference to the planet, so every dish on our food menus carries five numbers.</p></div>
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
<h2>Example: Lion's Mane steak vs beef steak</h2>
<p>Water used: 99% less. Emissions: 93% less. Trees cut down: zero. Harm to biodiversity: 66% less. Cattle involved: none.</p>
<p style="margin-top:32px"><a class="btn btn-pink" href="/menu/evening/">See every dish's Climate Count</a></p>
</div>"""
page("/impact/", "Our Food Impact", "The Climate Count: Our Vegan Food's Environmental Impact | Love Shack",
     "Love Shack's Climate Count shows the water, emissions, deforestation and biodiversity saving of every vegan dish compared with its meat equivalent, backed by peer-reviewed research.",
     impact, lead="You've seen a calorie count on a menu. This is a Climate Count.", hero_img="cabbage", strip=PHOTOS_6)

suppliers = ('<div class="prose" style="margin-bottom:72px"><p style="font-size:20px">We\'d always rather work with suppliers who are smaller, artisanal and as local as possible.</p>'
             '<p>When we choose who to work with we look beyond the product. Is the business vegan? Where do the ingredients come from and how transparent is the supply chain? How is it packaged, delivered and produced? And does it fit who we are?</p></div>'
             + ed("duck", "Club Cultured tempeh", "<p>We were the first restaurant to cook with Club Cultured\'s tempeh. It\'s now stocked far and wide, including at Wagamama.</p>", ("clubcultured.com", "https://clubcultured.com/"))
             + ed("noodles", "Tofu from round the corner", "<p>Our tofu is made with European soya beans by a producer about a mile away on Brick Lane.</p>", flip=True)
             + ed("smoothie", "Sanctuary Coffee", "<p>Sanctuary Coffee donates £1 from every kilo sold to animal sanctuaries. We serve it with UK-made Moma oat milk.</p>")
             + ed("bloody-bar", "Jiddler\'s Tipple", "<p>Award-winning, gluten-free, carbon-negative craft beer brewed in North London.</p>", flip=True)
             + ed("ramen", "The Fungi Folk", "<p>Our cordyceps come from The Fungi Folk in Wales, the backbone of our mushroomy drinks.</p>")
             + ed("potatoes", "Friends &amp; neighbours", "<p>Some of the first products we ever stocked came from friends\' small businesses, and we still love championing them.</p>", flip=True))
page("/suppliers/", "Our Suppliers", "Our Suppliers | Small, Local & Vegan | Love Shack",
     "Love Shack works with small, artisanal, local suppliers: Club Cultured tempeh, Brick Lane tofu, Sanctuary Coffee, Jiddler's Tipple beer and more.",
     suppliers, section="about", lead="Smaller, artisanal and as local as possible.", hero_img="kimchi")

E0 = site["emails"]
EV = site["hire_url"].rstrip("/")
BOOK_EV = EV + "/#enquire"
H = site["hire"]


def specs(rows):
    return '<ul class="specs">' + "".join(f'<li><span class="n">{n}</span><span class="l">{l}</span></li>' for n, l in rows) + "</ul>"


def ptable(rows):
    return '<table class="ptable"><tbody>' + "".join(f"<tr><th scope=\"row\">{a}</th><td>{b}</td></tr>" for a, b in rows) + "</tbody></table>"


hire = (f'''<section class="space" data-rv>
<p class="eyebrow">The hidden arch</p><h2 class="cap">The Bunker</h2>
{specs([(c["n"], c["l"]) for c in H["bunker"]["capacity"]])}
<div class="space-body"><div class="prose"><p>{H["bunker"]["about"]}</p>
<ul>{"".join(f"<li>{x}</li>" for x in H["bunker"]["good_for"])}</ul>
<p><a class="arrow" href="{EV}/bunker">See The Bunker <span aria-hidden="true">→</span></a></p></div>
<div class="pair"><div class="ph p1" data-par="0.05"><img src="{ph('bloody-bar',900,1100)}" alt="{alt('bloody-bar')}" loading="lazy"></div><div class="ph p2"><img src="{ph('wonky',600,600)}" alt="{alt('wonky')}" loading="lazy"></div></div></div>
</section>

<section class="space" data-rv>
<p class="eyebrow">Full venue hire</p><h2 class="cap">The whole place</h2>
{specs([(c["n"], c["l"]) for c in H["venue"]["capacity"]])}
<div class="space-body"><div class="prose"><p>{H["venue"]["about"]}</p>
<ul>{"".join(f"<li>{x}</li>" for x in H["venue"]["good_for"])}</ul>
<p><a class="arrow" href="{BOOK_EV}">Enquire about the full site <span aria-hidden="true">→</span></a></p></div>
<div class="pair"><div class="ph p1" data-par="0.05"><img src="{ph('noodles',900,1100)}" alt="{alt('noodles')}" loading="lazy"></div><div class="ph p2"><img src="{ph('ramen',600,600)}" alt="{alt('ramen')}" loading="lazy"></div></div></div>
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
     ctas=[("Check dates & book", BOOK_EV, "btn-ink"), ("Hire FAQ", EV + "/#faq", "btn-ghost")], hero_img="brulee", extra_ld=[venue_ld, whole_ld, hire_faq_ld])

E = site["emails"]
contact = f"""<div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:40px">
<div><h2 style="font-size:40px;margin-bottom:16px">Say <span class="accent">ahoy</span></h2>
<dl style="margin:0;display:grid;gap:12px">
<div><dt class="groove">General</dt><dd style="margin:0"><a href="mailto:{E['hello']}">{E['hello']}</a> · <a href="tel:{site['phone_intl']}">{site['phone']}</a></dd></div>
<div><dt class="groove">Events &amp; big groups</dt><dd style="margin:0"><a href="mailto:{E['events']}">{E['events']}</a></dd></div>
<div><dt class="groove">Space hire</dt><dd style="margin:0"><a href="mailto:{E['hire']}">{E['hire']}</a></dd></div>
<div><dt class="groove">Jobs</dt><dd style="margin:0"><a href="mailto:{E['jobs']}">{E['jobs']}</a></dd></div>
<div><dt class="groove">Operations &amp; suppliers</dt><dd style="margin:0"><a href="mailto:{E['operations']}">{E['operations']}</a></dd></div>
</dl></div>
<form name="contact" method="POST" action="/thanks/" data-netlify="true" netlify-honeypot="bot-field" style="display:grid;gap:16px">
<input type="hidden" name="form-name" value="contact"><p class="vh"><label>Leave this empty <input name="bot-field"></label></p>
<div class="field"><label for="c-name">Your name</label><input id="c-name" name="name" autocomplete="name" required></div>
<div class="field"><label for="c-email">Email</label><input id="c-email" name="email" type="email" autocomplete="email" required></div>
<div class="field"><label for="c-msg">Message</label><textarea id="c-msg" name="message" rows="5" required></textarea></div>
<button class="btn btn-pink" type="submit">Send message</button>
<p style="margin:0;font-size:14px">To book a table, please use <a href="{site['book_url']}">OpenTable</a>.</p>
</form></div>
<div id="hours" class="bg-ink" style="margin-top:72px;padding:clamp(24px,5vw,48px)">
<h2 style="font-size:40px;margin-bottom:28px">Hours &amp; <span class="mustard">location</span></h2>
{env.get_template('_hours.html').render()}
<p style="margin-top:28px"><a class="btn btn-pink" href="{site['maps_url']}">Open in Google Maps</a></p></div>
<div class="getting-here">
<div class="map"><iframe title="Map showing Love Shack at Cambridge Heath Road, London E2 9HA" src="https://www.openstreetmap.org/export/embed.html?bbox=-0.0640%2C51.5295%2C-0.0505%2C51.5350&amp;layer=mapnik&amp;marker=51.532254%2C-0.057219" loading="lazy"></iframe></div>
<div class="prose"><h2>Getting here</h2>
<ul>
<li><strong>Overground:</strong> Cambridge Heath station is right next to us, about 5 minutes from Liverpool Street.</li>
<li><strong>Tube:</strong> Bethnal Green (Central line) is a 5-minute walk.</li>
<li><strong>Bike:</strong> flat and quick from Shoreditch, Dalston and Mile End.</li>
<li><strong>Step-free access:</strong> there's a small step at the entrance and we have a ramp for wheelchairs and mobility scooters. Just ask, or call ahead on <a href="tel:{site['phone_intl']}">{site['phone']}</a>.</li>
<li><strong>Dogs:</strong> very welcome.</li>
</ul></div></div>"""
page("/contact/", "Find Us", "Contact & Opening Hours | Love Shack, Cambridge Heath Road, London E2 9HA",
     "Find Love Shack at Arch 298–299, Cambridge Heath Road, London E2 9HA. Opening hours, food service times, phone, email and directions.",
     contact, section="contact", hero_img="rum", lead=f"{site['address']['street']}, {site['address']['locality']} {site['address']['postcode']}. Halfway between Bethnal Green and Hackney.")

faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in faqs]}
faq_body = '<div class="faq" style="max-width:860px">' + "".join(f'<details><summary>{html.escape(f["q"])}</summary><p>{html.escape(f["a"])}</p></details>' for f in faqs) + "</div>" \
    + f'<p style="margin-top:40px">Still stuck? Email <a href="mailto:{E["hello"]}">{E["hello"]}</a> or call <a href="tel:{site["phone_intl"]}">{site["phone"]}</a>.</p>'
page("/faq/", "FAQs", "FAQs: Bookings, Dogs, Allergies, Groups & More | Love Shack",
     "Answers to common questions about Love Shack: bookings, opening hours, dogs, gluten-free and allergies, large groups, cakes, payment and private hire.",
     faq_body, lead="Everything you wanted to know, and a few things you didn't.", extra_ld=[faq_ld], hero_img="english", strip=PHOTOS_6)

# ---------- large groups ----------
gift_url = site.get("gift_url") or f"mailto:{E['hello']}?subject=Gift%20voucher"
groups = ('<div class="prose" style="margin-bottom:72px"><p style="font-size:20px">Birthdays, leaving dos, team nights and long-table feasts. Smaller groups can book straight through <a href="' + site["book_url"] + '">OpenTable</a>. For 15 or more, tell us what you\'re planning below and the events team will set it up.</p></div>'
          + ed("duck", "Long-table feasts", "<p>Tables of 15 or more pre-order from the food menu, so every plate lands together and nobody waits. Sharing plates, mushroom wings, duck pancakes, the lot.</p>", ("Send an enquiry", "#enquire"))
          + ed("wonky", "Drinks &amp; dancing", "<p>Drinks-only groups over 15 need a heads-up so we can save you space. For something more private, The Bunker hides behind a bookcase with its own bar.</p>", ("Send an enquiry", "#enquire"), flip=True)
          + ed("potatoes", "Take over the whole place", "<p>Three arches, a cocktail bar, a garden and a vegan kitchen for up to 250 guests, with nobody else on site.</p>", ("Venue hire", "/venue-hire/"))
          + f"""<div id="enquire" class="enquire" data-rv>
<div><h2 class="cap">Group enquiry</h2><p>Fill this in and the events team will email you back with availability and next steps. Prefer email? <a href="mailto:{E['events']}">{E['events']}</a></p>
<ul class="ticks"><li>15+ guests: food pre-order</li><li>Drinks-only 15+: let us know first</li><li>Everything's vegan, including any cake you bring</li><li>Dogs welcome</li></ul></div>
<form name="group-booking" method="POST" action="/thanks/" data-netlify="true" netlify-honeypot="bot-field" class="form-grid">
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
page("/groups/", "Large Groups", "Large Group Bookings in East London | Vegan Group Dining | Love Shack",
     "Book a large group at Love Shack, Cambridge Heath: long-table vegan feasts, birthdays, team dinners and drinks for 15+. Send a group enquiry to our events team.",
     groups, section="groups", lead="Long tables, big plates, bigger cocktails. Bring everyone.",
     ctas=[("Send a group enquiry", "#enquire", "btn-ink"), ("Book under 15 on OpenTable", site["book_url"], "btn-ghost")], hero_img="ramen")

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
     ctas=[("Buy a gift voucher", gift_url, "btn-ink")], hero_img="smoothie")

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
<p><a class="arrow" href="/impact/">How we count it <span aria-hidden="true">→</span></a></p></div>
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
     ctas=[("Book a table", site["book_url"], "btn-ink"), ("Pickle backs", "#pickles", "btn-ghost")], hero_img="tickle", extra_ld=[fp_ld])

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
- Venue hours: {venue_hours}
- Food service: {food_hours}
- Mushroom Mondays: 25% off mushroom dishes on Monday nights, bookings only.
- Book a table: {site['book_url']}
- Events and tickets: {site['events_url']} · Private hire: {site['hire_url']}
- Contact: {E['hello']}, {site['phone']}. Events: {E['events']}
- Rated {reviews['rating']} on Google from {reviews['count']} reviews (as of {reviews['as_of']}).
- Groups of 15+ need a food pre-order. Cakes brought in must be vegan. No American Express. 12.5% discretionary service charge, 100% to staff.

## Pages
- [Home]({site['url']}/)
- [All menus]({site['url']}/menu/)
""" + "".join(f"- [{m['name']}]({site['url']}/menu/{m['slug']}/): {m['description']}\n" for m in menus) + f"""- [About and mission]({site['url']}/about/)
- [Climate Count / food impact]({site['url']}/impact/)
- [Suppliers]({site['url']}/suppliers/)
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
/mission                         /about/#mission       301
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
