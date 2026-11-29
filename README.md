# Love Shack website

Static site for www.loveshackldn.com, built to replace Wix. It's fast, every word is real HTML text, and it carries structured data for Google and AI assistants.

## Editing
All content lives in `data/`:
- `menus.json`: every menu, section, dish, price, allergen, GF flag and Climate Count
- `site.json`: address, phone, emails, booking/events links, opening hours
- `faqs.json`: FAQ page and the "Ask us" chat answers (`k` = keywords the chat matches on)

Run `python3 build.py` (needs `pip install jinja2`) to rebuild into `dist/`.

## What's in it
- Pages: home, menus hub, evening / brunch / lunch / drinks menus, about (with mission), impact, suppliers, venue hire, contact & hours, FAQs, 404
- Menus as real text with dietary filters (gluten-free, no nuts / soy / sesame)
- schema.org JSON-LD: Restaurant + BarOrPub, Menu / MenuSection / MenuItem with prices, FAQPage, BreadcrumbList, ReserveAction (OpenTable)
- `sitemap.xml`, `robots.txt` (welcomes Google and AI crawlers), `llms.txt` + `llms-full.txt` (plain-text summary and full menus for AI assistants), `menu.json`
- `_redirects`: 301s from old Wix URLs so Google rankings carry over
- "Ask us" chat: answers FAQs, says if you're open right now, and finds dishes on the menus. Runs in the browser with no running costs.
- Netlify Forms for newsletter and contact form

## Hosting: Netlify
Publish directory: `dist` · Build command: `pip install jinja2 && python3 build.py`

## Before go-live
1. Migrate the 15 blog posts and add `/blog` + `/post/*` redirects
2. Copy photos off Wix into `static/img/` (they currently load from static.wixstatic.com)
3. Confirm hours (weekday lunch Wed–Fri 12:00–15:00?) and the drinks health-claims wording
4. Point DNS for loveshackldn.com at Netlify; submit the sitemap in Google Search Console
5. Update Google Business Profile website link and menu link to /menu/
