"""Review QR code + printable A6 table card -> static/print/. Run: python3 tools/make_review_card.py"""
import json, base64, io, asyncio, qrcode
from pathlib import Path
from playwright.async_api import async_playwright
ROOT = Path(__file__).resolve().parent.parent
site = json.loads((ROOT / "data/site.json").read_text())
out = ROOT / "static/print"; out.mkdir(parents=True, exist_ok=True)
qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=20, border=2)
qr.add_data(site["review_url"]); qr.make(fit=True)
img = qr.make_image(fill_color="#CF4510", back_color="white")
img.save(out / "review-qr.png")
buf = io.BytesIO(); img.save(buf, format="PNG"); q64 = base64.b64encode(buf.getvalue()).decode()
f64 = lambda n: base64.b64encode((ROOT / "tools" / n).read_bytes()).decode()
html = f"""<!doctype html><html><head><meta charset="utf-8"><title>Love Shack review card</title><style>
@font-face{{font-family:D;src:url(data:font/woff2;base64,{f64('big-shoulders-display-latin-900-normal.woff2')})}}
@font-face{{font-family:B;src:url(data:font/woff2;base64,{f64('roboto-mono-latin-400-normal.woff2')})}}
@page{{size:105mm 148mm;margin:0}} body{{margin:0;font:9pt/1.4 B;color:#2a2420}}
.c{{width:105mm;height:148mm;padding:10mm;box-sizing:border-box;display:flex;flex-direction:column;align-items:center;text-align:center;border:3mm solid #F05A1E}}
h1{{font:38pt/.85 D;color:#F05A1E;text-transform:uppercase;margin:4mm 0 3mm}} img{{width:58mm;height:58mm;margin:3mm 0}}
.s{{font:14pt/1 D;text-transform:uppercase;letter-spacing:.02em}} .f{{margin-top:auto;font-size:7pt;letter-spacing:.1em;text-transform:uppercase}}
</style></head><body><div class="c"><div class="s">Loved it?</div><h1>Leave us a review</h1>
<p>Scan with your phone camera. It takes a minute and helps a small independent more than you'd think.</p>
<img src="data:image/png;base64,{q64}" alt=""><div class="s">Thank you! ♥</div><div class="f">Love Shack · Cambridge Heath · @loveshack_ldn</div></div></body></html>"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome"); pg = await b.new_page()
        await pg.set_content(html); await pg.wait_for_timeout(200)
        await pg.pdf(path=str(out / "review-table-card-A6.pdf"), width="105mm", height="148mm", print_background=True)
        await b.close()
asyncio.run(main()); print("ok")
