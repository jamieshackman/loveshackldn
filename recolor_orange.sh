#!/bin/sh
# Turns a diva build folder orange-led: pink -> original Love Shack orange, pink tint -> orange tint.
# The pink-pop accent file is left as-is so pink remains as a highlight.
set -e
D="$1"
find "$D" -name '*.css' ! -name 'accent-pinkpop.css' -exec sed -i -e 's/#F5054F/#F05A1E/gI' -e 's/#FFE8EE/#FFE6D9/gI' {} +
find "$D" -name '*.html' -exec sed -i -e 's/#F5054F/#F05A1E/gI' -e 's/#FFE8EE/#FFE6D9/gI' {} +
