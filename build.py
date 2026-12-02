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
TODAY = datetime.date.today().isoformat()
BUILD_ID = datetime.datetime.now().strftime("%Y%m%d%H%M")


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
      faves=faves, faqs=faqs, jsonld=[restaurant, website_ld])

# ---------- menus ----------
hub = "".join(
    f'<a class="card-link" href="/menu/{m["slug"]}/"><div class="ph" style="height:380px"><img src="{ph(m["hero"], 600, 760)}" alt="{html.escape(alt(m["hero"]))}" loading="lazy"></div>'
    f'<h2 class="cap">{m["name"]}</h2><p class="sub" style="margin:4px 0 0">{m["served"]}</p><p style="margin:8px 0 0">{html.escape(m["description"])}</p></a>'
    for m in menus)
page("/menu/", "Food & Drink", "Vegan Menus: Dinner, Brunch, Lunch & Cocktails | Love Shack",
     "All Love Shack menus in one place: vegan evening menu, weekend brunch, Sri Lankan weekday lunch, cocktails and drinks. Cambridge Heath, East London.",
     f'<div class="grid">{hub}</div><p style="margin-top:48px;max-width:720px">Everything we serve is 100% vegan. Dishes are labelled for gluten, nuts, soy, sesame, mustard and coconut, and you can filter each menu. Please tell us about any allergies before you order.</p>',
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

cc_rows = "".join(f'<div style="background:#fff;border-radius:24px;padding:24px"><h3 style="font-size:22px;margin:0 0 6px">{c["label"]}</h3><p style="margin:0">{c["text"]}</p></div>' for c in legend["climate"]["icons"])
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
hire = ('<div class="prose" style="margin-bottom:72px"><p style="font-size:20px">Love Shack is a restaurant, cocktail bar and large events space across three exposed-brick Victorian railway arches in Cambridge Heath. Book a corner, an arch or the whole place.</p></div>'
        + ed("wonky", "Parties &amp; celebrations", "<p>Birthdays, engagements, leaving dos and kids\' parties. Cocktails, sharing plates and a room that\'s all yours.</p>", ("Check dates &amp; enquire", site["hire_url"]))
        + ed("duck", "Group feasts", f"<p>Tables of 15 or more pre-order from the food menu, so everything lands at once and nobody waits. Drinks-only groups over 15: email <a href=\"mailto:{E0['events']}\">{E0['events']}</a>.</p>", ("Plan a group booking", site["hire_url"]), flip=True)
        + ed("tickle", "Supper clubs, talks &amp; launches", "<p>From mushroom talks to raves. Bring the idea and we\'ll bring the arches, the bar and the kitchen.</p>", ("Email Lonan about space hire", f"mailto:{E0['hire']}"))
        + '<div class="prose" style="margin-top:72px"><h2>Good to know</h2><ul><li>Everything on site is vegan, including any cake you bring. We also make celebration cakes in-house.</li><li>The whole venue is dog friendly.</li></ul></div>')
page("/venue-hire/", "Venue Hire", "Venue Hire East London | Private Hire & Party Venue in Railway Arches | Love Shack",
     "Hire Love Shack for birthdays, kids' parties, private hire and events: three Victorian railway arches with a cocktail bar and 100% vegan kitchen in Cambridge Heath, E2.",
     hire, section="hire", lead="Three arches, a cocktail bar and a vegan kitchen. Your party.",
     ctas=[("Check dates & enquire", site["hire_url"], "btn-ink"), ("What's on", site["events_url"], "btn-ghost")], hero_img="cocktail", strip=PHOTOS_8)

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
<div id="hours" class="bg-ink" style="margin-top:72px;border-radius:24px;padding:clamp(24px,5vw,48px)">
<h2 style="font-size:40px;margin-bottom:28px">Hours &amp; <span class="mustard">location</span></h2>
{env.get_template('_hours.html').render()}
<p style="margin-top:28px"><a class="btn btn-pink" href="{site['maps_url']}">Open in Google Maps</a></p></div>"""
page("/contact/", "Find Us", "Contact & Opening Hours | Love Shack, Cambridge Heath Road, London E2 9HA",
     "Find Love Shack at Arch 298–299, Cambridge Heath Road, London E2 9HA. Opening hours, food service times, phone, email and directions.",
     contact, section="contact", hero_img="rum", lead=f"{site['address']['street']}, {site['address']['locality']} {site['address']['postcode']}. Halfway between Bethnal Green and Hackney.")

faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in faqs]}
faq_body = '<div class="faq" style="max-width:860px">' + "".join(f'<details><summary>{html.escape(f["q"])}</summary><p>{html.escape(f["a"])}</p></details>' for f in faqs) + "</div>" \
    + f'<p style="margin-top:40px">Still stuck? Email <a href="mailto:{E["hello"]}">{E["hello"]}</a> or call <a href="tel:{site["phone_intl"]}">{site["phone"]}</a>.</p>'
page("/faq/", "FAQs", "FAQs: Bookings, Dogs, Allergies, Groups & More | Love Shack",
     "Answers to common questions about Love Shack: bookings, opening hours, dogs, gluten-free and allergies, large groups, cakes, payment and private hire.",
     faq_body, lead="Everything you wanted to know, and a few things you didn't.", extra_ld=[faq_ld], hero_img="english", strip=PHOTOS_6)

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
- Groups of 15+ need a food pre-order. Cakes brought in must be vegan. No American Express. 12.5% discretionary service charge, 100% to staff.

## Pages
- [Home]({site['url']}/)
- [All menus]({site['url']}/menu/)
""" + "".join(f"- [{m['name']}]({site['url']}/menu/{m['slug']}/): {m['description']}\n" for m in menus) + f"""- [About and mission]({site['url']}/about/)
- [Climate Count / food impact]({site['url']}/impact/)
- [Suppliers]({site['url']}/suppliers/)
- [Venue hire]({site['url']}/venue-hire/)
- [FAQs]({site['url']}/faq/)
- [Contact, hours and location]({site['url']}/contact/)

## Optional
- [Full menus as markdown]({site['url']}/llms-full.txt)
- [Full menus as JSON]({site['url']}/menu.json)
"""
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
# TODO before go-live: migrate blog posts, then map /blog and /post/* here
""")
print(f"Built {len(pages)} pages into {DIST}")
