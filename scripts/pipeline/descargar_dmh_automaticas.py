# descargar_dmh_automaticas.py — estaciones AUTOMÁTICAS de nivel de la DMH (https://www.meteorologia.gov.py/nivel-rio/indexautomatica.php).
# La página solo muestra la última lectura de cada estación (fecha, nivel del día, variación diaria; se actualiza cada 10 minutos)
# y no publica historia: la serie se arma guardando lo que muestra en cada corrida (un pedido por corrida).
#   data/raw/dmh_automaticas/lecturas.csv  una fila por (estación, fecha, nivel, variación) distinta, con la hora de la primera
#                                          consulta en que apareció (consultado_utc). Nunca se borra nada.
# Empezó el 13/12/2026 (Jejuí en Liberación, Aguaray en Santa Rosa del Aguaray, Ypané en el puente de la RN 3, y las demás de
# la página). NO se usa en el modelo ni en la página todavía. 'MANTENIMIENTO' o 'S/D' quedan como faltante (nivel vacío).
# Uso: python -m pipeline.descargar_dmh_automaticas
import html
import re
from datetime import datetime, timezone

import pandas as pd
import requests

from pipeline.rutas import ROOT

URL = 'https://www.meteorologia.gov.py/nivel-rio/indexautomatica.php'
HEADERS = {'User-Agent': 'Mozilla/5.0 (compatible; crecidas-rio-paraguay/1.0; datos publicos)'}
DEST = ROOT / 'data' / 'raw' / 'dmh_automaticas' / 'lecturas.csv'
COLS = ['consultado_utc', 'cuenca', 'estacion', 'fecha', 'nivel_m', 'variacion_cm', 'texto_original']


def limpiar(x):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', x))).strip()


def leer(texto):
    """Filas de las tablas, con el nombre de la cuenca (el <h3> que precede a cada tabla)."""
    filas, cuenca = [], None
    for m in re.finditer(r'<h3>(.*?)</h3>|<tr>(.*?)</tr>', texto, flags=re.S):
        if m.group(1) is not None: cuenca = limpiar(m.group(1)); continue
        tds = [limpiar(t) for t in re.findall(r'<td[^>]*>(.*?)</td>', m.group(2), flags=re.S)]
        if len(tds) != 4: continue
        est, f, niv, var = tds
        fecha = pd.to_datetime(f, format='%d-%m-%Y', errors='coerce')
        nv = re.fullmatch(r'(-?\d+(?:\.\d+)?) m', niv); vr = re.fullmatch(r'(-?\d+(?:\.\d+)?) cm', var)
        filas.append(dict(cuenca=cuenca, estacion=est, fecha=None if pd.isna(fecha) else fecha.strftime('%Y-%m-%d'),
                          nivel_m=float(nv.group(1)) if nv else None, variacion_cm=float(vr.group(1)) if vr else None,
                          texto_original=' | '.join(tds)))
    return filas


def main():
    r = requests.get(URL, headers=HEADERS, timeout=60); r.raise_for_status()
    filas = leer(r.text)
    if not filas: raise RuntimeError('dmh_automaticas: la página no trajo ninguna fila (¿cambió el formato?)')
    ahora = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    N = pd.DataFrame(filas).assign(consultado_utc=ahora)[COLS]
    DEST.parent.mkdir(parents=True, exist_ok=True)
    A = pd.read_csv(DEST, dtype=str) if DEST.exists() else pd.DataFrame(columns=COLS)
    clave = ['estacion', 'fecha', 'nivel_m', 'variacion_cm']
    norm = lambda D: D[clave].astype(str).apply(lambda c: c.str.replace(r'\.0$', '', regex=True).replace({'nan': '', 'None': ''}))
    vistos = set(map(tuple, norm(A).values)) if len(A) else set()
    nuevas = N[[tuple(x) not in vistos for x in norm(N).values]]
    if len(nuevas): pd.concat([A, nuevas.astype(str).replace({'nan': '', 'None': ''})], ignore_index=True).to_csv(DEST, index=False)
    print(f'dmh_automaticas: {len(N)} estaciones leídas, {len(nuevas)} lecturas nuevas')
    for _, x in N[N.estacion.str.contains('Jeju|Aguaray|Ypan', regex=True)].iterrows():
        print(f"  {x.estacion}: {x.fecha} {x.nivel_m} m (variación diaria {x.variacion_cm} cm)")


if __name__ == '__main__':
    main()
