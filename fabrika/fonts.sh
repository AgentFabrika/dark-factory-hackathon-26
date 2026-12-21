#!/usr/bin/env bash
set -eu
base=/usr/share/fonts/truetype/artifacts
for rec in 'dm-mono DMMono_400Regular Mono' 'barlow-condensed BarlowCondensed_700Bold Head' 'lora Lora_400Regular Serif' 'ibm-plex-sans IBMPlexSans_400Regular Sans' 'ibm-plex-sans IBMPlexSans_700Bold Bold'; do
 set -- $rec; pyftsubset "$base/$1/$2.ttf" --unicodes='U+0020-007E,U+00A0-017F,U+2000-206F,U+2190-2199,U+2212,U+00B0,U+00B7,U+00D7,U+25CF' --flavor=woff --output-file=fonts/$3.woff
 cp "$base/$1/OFL.txt" "fonts/$1-OFL.txt"
done
