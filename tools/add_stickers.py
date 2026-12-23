"""Adds the Dec 2026 sticker sheet to a built preview copy's home page (preview only)."""
import re, sys
p = sys.argv[1] + "/index.html"; base = sys.argv[2]
h = open(p).read()
def s(name, style): return f'<img class="stk" src="{base}/img/new-{name}.png" alt="" aria-hidden="true" loading="lazy" style="{style}">'
spots = [  # (section opening tag, stickers)
 ('<section class="mission-band"', [s("s3_3","width:130px;left:3%;top:-50px;--r:-12deg"), s("s5_1","width:150px;right:4%;bottom:-30px;--r:6deg")]),
 ('<section class="section bg-ink">', [s("s1_3","width:120px;right:2%;top:-60px;--r:8deg")]),
 ('<section class="fp-feature"', [s("s2_1","width:140px;left:47%;top:-70px;--r:-6deg")]),
 ('<section class="section reviews"', [s("s5_2","width:110px;left:1%;bottom:10px;--r:-4deg")]),
 ('<section class="praise"', [s("s4_2","width:140px;right:3%;top:-70px;--r:0deg")]),
 ('<section class="section bg-orange">', [s("s6_4","width:110px;right:3%;bottom:-40px;--r:12deg")]),
 ('<section class="section groups-band"', [s("s3_5","width:130px;right:4%;bottom:-30px;--r:8deg")]),
 ('<section class="section bg-tint">', [s("s2_4","width:110px;right:3%;bottom:-36px;--r:-10deg")]),
 ('<section class="section bg-ink" id="hours">', [s("s6_6","width:150px;right:3%;top:-60px;--r:4deg")]),
 ('<section class="ig"', [s("s1_4","width:110px;left:2%;top:-60px;--r:-8deg")]),
]
for tag, imgs in spots:
    i = h.find(tag)
    if i < 0: print("missing", tag); continue
    j = h.index(">", i) + 1
    h = h[:j] + "".join(imgs) + h[j:]
open(p, "w").write(h)
