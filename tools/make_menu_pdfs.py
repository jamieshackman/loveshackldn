"""Build printable A4 PDF menus from data/menus.json -> static/menus/love-shack-<slug>-menu.pdf
Run: python3 tools/make_menu_pdfs.py   (needs playwright + Chrome)"""
import json, base64, html, re, asyncio
from pathlib import Path
from playwright.async_api import async_playwright
ROOT = Path(__file__).resolve().parent.parent
M = json.loads((ROOT / "data/menus.json").read_text())
site = json.loads((ROOT / "data/site.json").read_text())
T = ROOT / "tools"
f64 = lambda n: base64.b64encode((T / n).read_bytes()).decode()
AL = M["legend"]["allergens"]

def money(v):
    s = str(v)
    fmt = lambda n: f"£{float(n):.2f}" if "." in n else f"£{n}"
    if re.fullmatch(r"\d+(\.\d+)?", s): return fmt(s)
    return re.sub(r"(?<![\w.£])(\d+(?:\.\d+)?)(?![\d.]|%|ml|oz|g\b)", lambda m: fmt(m.group(1)), s)

CSS = f"""
@font-face{{font-family:D;src:url(data:font/woff2;base64,{f64('big-shoulders-display-latin-900-normal.woff2')})}}
@font-face{{font-family:B;src:url(data:font/woff2;base64,{f64('roboto-mono-latin-400-normal.woff2')})}}
@font-face{{font-family:B;font-weight:700;src:url(data:font/woff2;base64,{f64('roboto-mono-latin-700-normal.woff2')})}}
@page{{size:A4;margin:14mm 13mm 16mm}}
*{{box-sizing:border-box}} body{{font:8.6pt/1.42 B,monospace;color:#2a2420;margin:0}}
.top{{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:2.5pt solid #F05A1E;padding-bottom:6pt;margin-bottom:10pt}}
.brand{{font:40pt/0.85 D;color:#F05A1E;text-transform:uppercase}}
.mname{{font:26pt/0.9 D;text-transform:uppercase;text-align:right}}
.served{{font-size:7.5pt;text-transform:uppercase;letter-spacing:.08em;text-align:right;margin-top:3pt}}
.intro{{font-size:8pt;margin:0 0 8pt}}
.cols{{columns:2;column-gap:12mm}}
h2{{font:17pt/1 D;color:#CF4510;text-transform:uppercase;margin:10pt 0 4pt;break-after:avoid}}
.note{{font-size:7.4pt;font-style:italic;margin:0 0 5pt}}
.it{{break-inside:avoid;margin:0 0 6pt}}
.row{{display:flex;justify-content:space-between;gap:8pt;font-weight:700;text-transform:uppercase;font-size:8.4pt}}
.row .p{{white-space:nowrap}}
.d{{margin:1pt 0 0}}
.tags{{font-size:6.8pt;color:#CF4510;letter-spacing:.04em;margin-top:1pt}}
.foot{{margin-top:10pt;border-top:1pt solid #ccc;padding-top:6pt;font-size:6.8pt;column-span:all}}
"""

def build(m):
    parts = [f'<div class="top"><div class="brand">Love Shack</div><div><div class="mname">{html.escape(m["name"])}</div><div class="served">{html.escape(m["served"])}</div></div></div>']
    if m.get("intro"): parts.append(f'<p class="intro">{html.escape(m["intro"])}</p>')
    parts.append('<div class="cols">')
    for s in m["sections"]:
        parts.append(f'<h2>{html.escape(s["name"])}</h2>')
        if s.get("note"): parts.append(f'<p class="note">{html.escape(s["note"])}</p>')
        for i in s["items"]:
            price = money(i["pt"]) if i.get("pt") else (money(i["p"]) if i.get("p") not in (None, "") else "")
            tags = [M["legend"]["diet"].get(d, d) for d in (i.get("diet") or [])] + [f"Contains {AL.get(a, a).lower()}" for a in (i.get("a") or [])]
            parts.append(f'<div class="it"><div class="row"><span>{html.escape(i["n"])}</span><span class="p">{price}</span></div>'
                         + (f'<p class="d">{html.escape(i["d"])}</p>' if i.get("d") else "")
                         + (f'<div class="tags">{" · ".join(tags)}</div>' if tags else "") + "</div>")
    a = site["address"]
    parts.append(f'<div class="foot">100% vegan. {" ".join(html.escape(n) for n in M["legend"]["notes"])}<br>Love Shack · {a["street"]}, {a["locality"]} {a["postcode"]} · {site["phone"]} · loveshackldn.com · Full allergen guide: loveshackldn.com/allergens</div></div>')
    return f'<!doctype html><html><head><meta charset="utf-8"><title>Love Shack {html.escape(m["name"])}</title><style>{CSS}</style></head><body>{"".join(parts)}</body></html>'

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome")
        pg = await b.new_page()
        for m in M["menus"]:
            await pg.set_content(build(m)); await pg.wait_for_timeout(200)
            out = ROOT / "static/menus" / f"love-shack-{m['slug']}-menu.pdf"
            await pg.pdf(path=str(out), format="A4", print_background=True, prefer_css_page_size=True)
            print("wrote", out.name)
        await b.close()
asyncio.run(main())
