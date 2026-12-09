#!/bin/sh
# Applies the Dec 2026 palette to a diva build: pink->Spanish Orange, pink tint->Alabaster, teal->Pacific Blue.
set -e
D="$1"
find "$D" \( -name '*.css' -o -name '*.html' \) ! -name 'accent-palette.css' -exec sed -i -e 's/#F5054F/#F4680A/gI' -e 's/#FFE8EE/#F0EBE5/gI' -e 's/#1FA3B8/#4E9DB8/gI' {} +
