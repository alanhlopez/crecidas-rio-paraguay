# control_mapa.py — control antes de publicar el terreno del mapa (agregado el 14/12/2026, después de que la copia vieja de
# data/processed pisara el mapa publicado entre el 12/12 06:18 y el 14/12).
# (a) el sha256 de data/processed/terreno_asuncion.json tiene que ser el del último terreno aprobado (data/mapa/terreno_aprobado.sha256);
# (b) con el río en 5,5 m (arriba de 5 m) el mapa tiene que marcar más de 0 km² bajo el agua del lado de Asunción
#     (misma regla que web/mapa.js: celdas bajo el nivel conectadas al cauce por vecinas en cruz, sin cauce ni rellenos).
# Si algo falla, actualizar.py NO copia el terreno a web/data (queda el anterior) y el aviso queda en data/processed/control_mapa.json,
# que lee el resumen diario. Para aprobar un terreno nuevo: python -m pipeline.control_mapa --aprobar (a mano, después de revisarlo).
# (c) desde el 23/12/2026 la página usa web/data/terreno_inicial.json (al entrar) y web/data/terreno_ampliado.json (al alejarse), que
#     la cadena no genera ni copia: el sha256 de cada uno tiene que ser el aprobado (data/mapa/terrenos_web_aprobados.sha256). Si no,
#     AVISO en control_mapa.json (no frena nada: la cadena no los toca). Aprobar: python -m pipeline.control_mapa --aprobar-web
import base64
import hashlib
import json
import sys
from collections import deque
from datetime import datetime, timezone

from pipeline.rutas import PROC, ROOT, WEB_DATA

ARCH = 'terreno_asuncion.json'
APROBADO = ROOT / 'data' / 'mapa' / 'terreno_aprobado.sha256'
SALIDA = PROC / 'control_mapa.json'
NIVEL_PRUEBA = 5.5
WEB_TERRENOS = ['terreno_inicial.json', 'terreno_ampliado.json']
APROBADOS_WEB = ROOT / 'data' / 'mapa' / 'terrenos_web_aprobados.sha256'


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def km2_asuncion(t, nivel):
    nx, ny = int(t['ancho']), int(t['alto']); n = nx * ny
    q = base64.b64decode(t['alturas_b64'])
    if 'clases_b64' not in t: return 0.0
    p = base64.b64decode(t['clases_b64']); r = base64.b64decode(t['relleno_b64']) if 'relleno_b64' in t else None
    cla = lambda i: (p[i >> 2] >> ((i & 3) * 2)) & 3
    rel = (lambda i: (r[i >> 3] >> (i & 7)) & 1) if r else (lambda i: 0)
    qlim = (float(t['cero_hidrometrico_msnm']) + nivel - 50) * 10 + 1e-6
    vis = bytearray(n); cola = deque()
    for i in range(n):
        if cla(i) & 1 and q[i] <= qlim: vis[i] = 1; cola.append(i)
    while cola:
        i = cola.popleft(); x = i % nx
        for j in (i - 1 if x > 0 else -1, i + 1 if x < nx - 1 else -1, i - nx, i + nx):
            if 0 <= j < n and not vis[j] and q[j] <= qlim: vis[j] = 1; cola.append(j)
    celdas = sum(1 for i in range(n) if vis[i] and not (cla(i) & 1) and not rel(i) and (cla(i) >> 1))
    return round(celdas * float(t.get('celda_m2', 861)) / 1e6, 2)


def verificar():
    pp, pw = PROC / ARCH, WEB_DATA / ARCH
    ap = APROBADO.read_text().split()[0] if APROBADO.exists() else None
    sp, sw = sha(pp), sha(pw); motivos = []
    if not ap: motivos.append('no hay terreno aprobado (data/mapa/terreno_aprobado.sha256)')
    elif sp != ap: motivos.append('data/processed/terreno_asuncion.json no es el terreno aprobado')
    km2 = None
    try:
        km2 = km2_asuncion(json.load(open(pp)), NIVEL_PRUEBA)
        if not km2 > 0: motivos.append(f'con el río en {NIVEL_PRUEBA} m el mapa marca {km2} km² del lado de Asunción (debería ser más de 0)')
    except Exception as e:
        motivos.append(f'no se pudo leer el terreno ({type(e).__name__}: {e})')
    ok = not motivos
    # (c) terrenos que usa la página (fijos en web/data)
    apw = dict(l.split()[1::-1] for l in APROBADOS_WEB.read_text().splitlines() if l.strip()) if APROBADOS_WEB.exists() else {}
    web = {}
    for f in WEB_TERRENOS:
        s = sha(WEB_DATA / f); web[f] = dict(sha=s, aprobado=apw.get(f), ok=bool(s and s == apw.get(f)))
        if not web[f]['ok']: motivos_web = web.setdefault('_motivos', []); motivos_web.append(f'web/data/{f} ' + ('no existe' if not s else 'no es el aprobado' if apw.get(f) else 'no tiene hash aprobado'))
    try:
        km2_ini = km2_asuncion(json.load(open(WEB_DATA / WEB_TERRENOS[0])), NIVEL_PRUEBA)
        if not km2_ini > 0: web.setdefault('_motivos', []).append(f'terreno_inicial.json: con el río en {NIVEL_PRUEBA} m marca {km2_ini} km² del lado de Asunción')
    except Exception as e:
        km2_ini = None; web.setdefault('_motivos', []).append(f'no se pudo leer terreno_inicial.json ({type(e).__name__}: {e})')
    res = dict(fecha_utc=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), ok=ok, motivos=motivos, sha_aprobado=ap, sha_processed=sp,
               sha_web_antes=sw, web_era_el_aprobado=(sw == ap), km2_asuncion_a_5_5_m=km2,
               terrenos_web_ok=not web.get('_motivos'), terrenos_web_motivos=web.pop('_motivos', []), terrenos_web=web, km2_inicial_a_5_5_m=km2_ini)
    json.dump(res, open(SALIDA, 'w'), indent=1, ensure_ascii=False)
    return res


def main():
    if '--aprobar' in sys.argv:
        s = sha(PROC / ARCH); APROBADO.parent.mkdir(parents=True, exist_ok=True)
        APROBADO.write_text(f'{s}  terreno_asuncion.json aprobado el {datetime.now():%Y-%m-%d}\n'); print('aprobado', s); return
    if '--aprobar-web' in sys.argv:
        APROBADOS_WEB.parent.mkdir(parents=True, exist_ok=True)
        APROBADOS_WEB.write_text(''.join(f'{sha(WEB_DATA / f)}  {f}  aprobado el {datetime.now():%Y-%m-%d}\n' for f in WEB_TERRENOS)); print(APROBADOS_WEB.read_text()); return
    r = verificar(); print('control_mapa:', 'bien' if r['ok'] else 'AVISO ' + '; '.join(r['motivos']), f"(km² Asunción a {NIVEL_PRUEBA} m: {r['km2_asuncion_a_5_5_m']})")
    print('control_mapa (terrenos de la página):', 'bien' if r['terrenos_web_ok'] else 'AVISO ' + '; '.join(r['terrenos_web_motivos']), f"(km² del inicial a {NIVEL_PRUEBA} m: {r['km2_inicial_a_5_5_m']})")


if __name__ == '__main__':
    main()
