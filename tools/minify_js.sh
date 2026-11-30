#!/bin/sh
# Minify assets/js/main.js into assets/js/main.min.js (needs terser: npm i -g terser, or set TERSER=/path/to/terser).
# The first line records the hash of the source so tools/theme_tool.py can refuse a stale copy.
set -e
cd "$(dirname "$0")/.."
T="${TERSER:-terser}"
H=$(python3 -c "import hashlib;print(hashlib.sha1(open('assets/js/main.js','rb').read()).hexdigest())")
printf '/*src:%s*/\n' "$H" > assets/js/main.min.js
"$T" assets/js/main.js --compress --mangle --comments false >> assets/js/main.min.js
echo "main.min.js: $(wc -c < assets/js/main.min.js) bytes (source $(wc -c < assets/js/main.js))"
