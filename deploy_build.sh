#!/bin/sh
# Builds every preview copy into docs/ (root, themes, diva-orange, orange).
set -e
rm -rf docs && BASE=/loveshackldn OUT=docs python3 build.py >/dev/null
for t in madre warm miami gta teal diva; do BASE=/loveshackldn/$t THEME=$t OUT=docs/$t python3 build.py >/dev/null; done
BASE=/loveshackldn/diva-orange THEME=diva ACCENT=orange OUT=docs/diva-orange python3 build.py >/dev/null
BASE=/loveshackldn/orange THEME=diva ACCENT=pinkpop OUT=docs/orange python3 build.py >/dev/null && ./recolor_orange.sh docs/orange
sed -e 's/accent-palette/accent-blocks/g' -e 's/#F4680A/#F5054F/gI' -e 's/#F99D45/#FF7AA2/gI' -e 's/#4E9DB8/#1FA3B8/gI' -e 's/#B4D5DD/#CDEDF2/gI' -e 's/#F0EBE5/#FFE8EE/gI' static/css/accent-palette.css > static/css/accent-blocks.css
echo '.accent-blocks .mission-band p:nth-of-type(2){color:#fff!important}.accent-blocks .marquee{background:#1FA3B8!important}.accent-blocks .marquee *{color:#fff!important}' >> static/css/accent-blocks.css
BASE=/loveshackldn/diva-blocks THEME=diva ACCENT=blocks OUT=docs/diva-blocks python3 build.py >/dev/null
BASE=/loveshackldn/palette THEME=diva ACCENT=palette OUT=docs/palette python3 build.py >/dev/null && ./recolor_palette.sh docs/palette
BASE=/loveshackldn/stickers THEME=diva ACCENT=palette OUT=docs/stickers python3 build.py >/dev/null && ./recolor_palette.sh docs/stickers && python3 tools/add_stickers.py docs/stickers /loveshackldn/stickers
for d in docs docs/*/; do rm -f $d/_redirects $d/sitemap.xml; done
for t in madre warm miami gta teal diva diva-orange orange palette diva-blocks stickers; do rm -f docs/$t/robots.txt; done
printf 'User-agent: *\nDisallow: /\n' > docs/robots.txt; touch docs/.nojekyll
