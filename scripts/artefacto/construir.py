# construir.py — genera la versión del artefacto de Claude.ai (tipo Dashboard) a partir de web/, y el manifiesto de lo que
# hay que subir. web/ es la única fuente: la página del artefacto no se edita a mano.
#
#   build/artefacto/files/   index.html y los .js tal como van en la colección files/ del artefacto
#   build/artefacto/manifiesto.json   archivos de datos (dataset -> archivo local, sha256) y archivos de página, marcando
#                                     cuáles cambiaron desde la última sincronización (data/artefacto_sync.json)
# Uso: python -m artefacto.construir
import hashlib
import json
import re
import shutil

from pipeline.rutas import ASU, PROC, ROOT, WEB

URL = 'https://claude.ai/artifact/GKtmyJwreYuaHzPCLtM19H'
OUT = ROOT / 'build' / 'artefacto'
ESTADO_SYNC = ROOT / 'data' / 'artefacto_sync.json'
JS = ['core.js', 'charts.js', 'corto.js', 'cuenca.js', 'registro.js', 'estado.js']
BASE_OSM_BLOB = '/_blob/9744ea7b4723962c0b22fa4413ebd8ac'  # base_osm.jpg ya subido al artefacto
EXTRA = {'diario': ASU}  # datasets del artefacto que la página web no usa (serie completa, para Sources)

# Textos de Sources para los datasets nuevos (los existentes conservan los suyos)
NUEVOS = {
    'corto_hoy': ('Proyección experimental del día', 'Proyección del modelo v2 emitida automáticamente con el último dato de la DMH; una por día, guardada sin cambios.'),
    'corto_eval': ('Proyecciones contra el nivel real', 'Cada proyección registrada (y la publicada del 8/12) comparada con el nivel que después publicó la DMH, por horizonte.'),
    'corto_eval_res': ('Error acumulado de las proyecciones', 'Error medio por horizonte de las proyecciones ya cumplidas, con el de suponer que el río se queda igual y el del backtest.'),
    'estado': ('Fechas de actualización', 'Fechas de los últimos datos de la DMH y la ANA y otros valores de la serie que usan los textos de la página.'),
    'afirmaciones': ('Verificación de frases', 'Condiciones con las que se verifica que las frases escritas a mano sigan siendo ciertas con los datos de hoy.'),
}

# Descripciones de datasets existentes que tenían fechas fijas (se reescriben sin fecha)
DESCRIPCIONES = {
    'diario': 'Serie diaria completa del Puerto de Asunción descargada de la DMH; se actualiza sola cada vez que la DMH publica un dato nuevo.',
    'proy': 'Últimos 66 días observados y franja de escenarios a 240 días a partir de 15 años análogos con El Niño.',
}
# Datasets que cambian con los datos (los demás son resultados de método, fijos)
DIARIOS = {'tray', 'crecidas', 'anual', 'analogos', 'proy', 'corto', 'cuenca', 'cuenca_series', 'diario', 'corto_hoy', 'corto_eval', 'corto_eval_res', 'estado', 'afirmaciones'}
SCHEDULE = 'Copia de github.com/alanhlopez/crecidas-rio-paraguay, donde los datos se actualizan cada 2 horas (6 a 22 h de Paraguay) cuando la DMH o la ANA publican; esta copia puede ir atrasada respecto del repositorio.'


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def pagina():
    s = (WEB / 'index.html').read_text()
    style = re.search(r'<style>\n(.*?)</style>', s, re.S).group(1)
    style = re.sub(r'/\* solo-web.*?/\* fin solo-web \*/\n', '', style, flags=re.S)
    body = s[s.index('<div class="rp'):s.index('<script src="dash-shim.js')]
    scripts = ''.join(f'<script src="{j}"></script>\n' for j in JS)
    html = f'<meta name="dash-one-writer">\n<meta name="dash-form" content="freeform">\n<style>\n{style}</style>\n\n{body}{scripts}'
    for bad in ('<script src="http', 'dash-shim', '?v='):
        assert bad not in html, f'la página del artefacto no debe tener {bad}'
    return html


def main():
    for sub in ('files', 'lote'):
        if (OUT / sub).exists(): shutil.rmtree(OUT / sub)
    (OUT / 'files').mkdir(parents=True)
    (OUT / 'files' / 'index.html').write_text(pagina())
    for j in JS:
        t = (WEB / j).read_text()
        if j == 'charts.js': t = t.replace("img.src = 'base_osm.jpg'", f"img.src = '{BASE_OSM_BLOB}'")
        (OUT / 'files' / j).write_text(t)
    prev = json.load(open(ESTADO_SYNC)) if ESTADO_SYNC.exists() else {'datasets': {}, 'files': {}}
    ds = {k: PROC / v for k, v in json.load(open(WEB / 'datasets.json')).items()}
    ds.update(EXTRA)
    datos = []
    for k, p in sorted(ds.items()):
        h = sha(p); ant = prev['datasets'].get(k, {})
        datos.append(dict(dataset=k, archivo=str(p.relative_to(ROOT)), nombre=p.name, formato=p.suffix[1:], sha256=h,
                          cambio=h != ant.get('sha256'), nuevo=k not in prev['datasets'] and k in NUEVOS,
                          titulo=NUEVOS.get(k, (None, None))[0], descripcion=NUEVOS.get(k, (None, DESCRIPCIONES.get(k)))[1],
                          schedule=SCHEDULE if k in DIARIOS else None, staleAfterHours=48 if k in DIARIOS else None))
    files = []
    for f in sorted((OUT / 'files').iterdir()):
        h = sha(f); files.append(dict(nombre=f.name, archivo=str(f.relative_to(ROOT)), sha256=h, cambio=h != prev['files'].get(f.name, {}).get('sha256')))
    man = dict(url=URL, datasets=datos, files=files)
    json.dump(man, open(OUT / 'manifiesto.json', 'w'), ensure_ascii=False, indent=1)
    cd = [d['dataset'] for d in datos if d['cambio']]; cf = [f['nombre'] for f in files if f['cambio']]
    print(f'artefacto: datos a subir: {", ".join(cd) or "ninguno"} | página: {", ".join(cf) or "sin cambios"}')
    return man


if __name__ == '__main__':
    main()
