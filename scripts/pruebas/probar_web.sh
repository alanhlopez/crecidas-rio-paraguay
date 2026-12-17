#!/bin/zsh
# Prueba de la web ANTES de cada push que toque web/ (y después, contra el sitio publicado).
#   scripts/pruebas/probar_web.sh            → sirve web/ en local (puerto 8790) y prueba esa copia
#   scripts/pruebas/probar_web.sh URL        → prueba esa URL (por ejemplo, el sitio publicado)
# Corre ciudades_web.mjs en escritorio (1280 px) y celular (390 px). Sale con código 1 si algo falla.
# Requiere Google Chrome y node (el mismo entorno de las capturas).
set -u
DIR=${0:a:h}; RAIZ=${DIR:h:h}
URL=${1:-}; SRV=""
if [ -z "$URL" ]; then
  python3 -m http.server 8790 --bind 127.0.0.1 --directory "$RAIZ/web" >/dev/null 2>&1 & SRV=$!
  URL="http://127.0.0.1:8790/"; sleep 1
fi
P=$(mktemp -d); "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --user-data-dir="$P" --remote-debugging-port=9333 about:blank >/dev/null 2>&1 & CH=$!
fin() { kill $CH 2>/dev/null; wait $CH 2>/dev/null; rm -rf "${P:?}"; [ -n "$SRV" ] && kill $SRV 2>/dev/null; }
trap fin EXIT
r=0
for w in 1280 390; do node "$DIR/ciudades_web.mjs" "$URL" $w || r=1; done
[ $r -eq 0 ] && echo "probar_web: OK" || echo "probar_web: FALLA (no publicar)"
exit $r
