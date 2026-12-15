"""lluvia.py — MONITOREO de lluvia en la cuenca (etapa 1, 15/12/2026). Dato de lluvia, no pronóstico del nivel: el modelo
publicado NO usa lluvia (la prueba en el modelo es la etapa 2, con la regla de experimentos/lluvia_diagnostico/REGLA.md).

Subcuencas (data/lluvia/subcuencas.geojson, HydroBASINS nivel 9; scripts/lluvia/armar_subcuencas.py):
  alta, incremental_este (Paraguay oriental + Apa), incremental_oeste (Chaco), incremental (las dos juntas; sin Pilcomayo).
Promedio por subcuenca: media de las celdas ponderada por la fracción de cada celda dentro de la subcuenca y por cos(lat).

1) MERGE (CPTEC/INPE), lluvia diaria observada, 0,1°: https://ftp.cptec.inpe.br/modelos/tempo/MERGE/GPM/DAILY/
   - El archivo del día D (rotulado 12 UTC de D) aparece ~02:30 UTC de D+1. Se bajan los días que faltan (como mucho MAX_DIAS
     por corrida, de a uno). Si todavía no está, queda el último día disponible y su fecha se muestra.
   - data/lluvia/merge_diaria.csv (fecha, subcuenca, mm). Recorte de la grilla en data/lluvia/grillas/merge/ (ignorado por git).
   - Acumulados de 7 y 14 días que terminan en el último día con dato (exigen todos los días) y su percentil frente a la misma
     ventana del calendario en 1998–2020. MERGE empieza en 1998: no hay 1991–2020 de esta fuente.
2) CHIRPS3-GEFS (CHC, UCSB), lluvia pronosticada para 10 días, 0,05°:
   https://data.chc.ucsb.edu/products/CHIRPS-GEFS/v3/10_day/global/{data,anom}/AAAA/c3g_[anom_]AAAA.MM.DD.tif
   - La emisión del día aparece ~09:20 UTC (a veces más tarde). Si todavía no está, se usa la anterior y se muestra su fecha.
   - Lectura parcial remota (solo la ventana de la cuenca). Lo normal = datos − anomalía (la anomalía es la diferencia en mm
     contra la climatología del propio CHC; el período de esa climatología no está documentado en su README: FALTA).
   - data/lluvia/chirps_gefs_10d.csv: una fila por emisión y subcuenca (es el archivo de la etapa 2; no se reescribe).
Salida para la página: data/processed/lluvia_cuenca.json.
Uso: python -m pipeline.lluvia                       (corrida diaria; también desde actualizar.py, no bloqueante)
     python -m pipeline.lluvia --historia ARCHIVO.tar.gz   (carga 1998–2024 desde el paquete de CPTEC)
"""
import argparse
import io
import json
import os
import re
import tarfile
import time
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd
import requests

from pipeline.rutas import PROC, ROOT

LL = ROOT / 'data' / 'lluvia'
SUBC = LL / 'subcuencas.geojson'
SERIE = LL / 'merge_diaria.csv'
GEFS = LL / 'chirps_gefs_10d.csv'
GRILLAS = LL / 'grillas'
SALIDA = PROC / 'lluvia_cuenca.json'
UA = {'User-Agent': 'crecidas-rio-paraguay (monitoreo de lluvia, 1 pedido por día)'}
MERGE_URL = 'https://ftp.cptec.inpe.br/modelos/tempo/MERGE/GPM/DAILY/{y}/{m:02d}/MERGE_CPTEC_{y}{m:02d}{d:02d}.grib2'
GEFS_URL = 'https://data.chc.ucsb.edu/products/CHIRPS-GEFS/v3/10_day/global/{t}/{y}/c3g_{a}{y}.{m:02d}.{d:02d}.tif'
BBOX = (-63.8, -25.8, -52.9, -13.9)   # O, S, E, N: cubre las tres subcuencas
ORDEN = ['incremental', 'incremental_este', 'incremental_oeste', 'alta']
NOMBRE = {'incremental': 'Incremental Porto Murtinho → Asunción', 'incremental_este': 'Margen izquierda (Paraguay oriental y Apa)',
          'incremental_oeste': 'Margen derecha (Chaco)', 'alta': 'Cuenca alta (aguas arriba de Porto Murtinho)'}
BASE = (1998, 2020)
MAX_DIAS = 20


# ---------- pesos por subcuenca ----------
def _geoms():
    """{subcuenca: lista de geometrías GeoJSON} (sin shapely: rasterio rasteriza los dict directamente)."""
    d = json.loads(SUBC.read_text(encoding='utf-8'))
    g = {f['properties']['subcuenca']: [f['geometry']] for f in d['features']}
    g['incremental'] = g['incremental_este'] + g['incremental_oeste']
    return g


def pesos(lons, lats, res, k=10):
    """lons, lats: centros de celda (lats de norte a sur). Devuelve {subcuenca: matriz de pesos normalizada}."""
    from rasterio import features
    from rasterio.transform import from_origin
    nx, ny = len(lons), len(lats)
    tr = from_origin(lons[0] - res / 2, lats[0] + res / 2, res / k, res / k)
    coslat = np.cos(np.radians(lats))[:, None]
    out = {}
    for nm, geom in _geoms().items():
        m = features.rasterize([(x, 1) for x in geom], out_shape=(ny * k, nx * k), transform=tr, fill=0, dtype='uint8')
        frac = m.reshape(ny, k, nx, k).mean(axis=(1, 3))
        w = frac * coslat
        out[nm] = w / w.sum()
    return out


def promedio(grilla, P):
    res = {}
    for nm, w in P.items():
        ok = np.isfinite(grilla) & (w > 0)
        res[nm] = float(np.nansum(grilla[ok] * w[ok]) / w[ok].sum()) if ok.any() else np.nan
        if ok.any() and w[ok].sum() < 0.95: res[nm] = np.nan   # falta más del 5% de la subcuenca
    return res


# ---------- MERGE ----------
MERGE_LON0, MERGE_LAT0, MERGE_RES = -120.05, -60.05, 0.1
_i0 = int(np.floor((BBOX[0] - MERGE_LON0) / MERGE_RES)); _i1 = int(np.ceil((BBOX[2] - MERGE_LON0) / MERGE_RES))
_j0 = int(np.floor((BBOX[1] - MERGE_LAT0) / MERGE_RES)); _j1 = int(np.ceil((BBOX[3] - MERGE_LAT0) / MERGE_RES))
MERGE_LONS = MERGE_LON0 + MERGE_RES * np.arange(_i0, _i1 + 1)
MERGE_LATS = (MERGE_LAT0 + MERGE_RES * np.arange(_j0, _j1 + 1))[::-1]   # norte → sur


def leer_merge(contenido):
    """GRIB2 de MERGE → (fecha, recorte de lluvia en mm, norte→sur). El primer mensaje es la lluvia (PREC); el segundo, NEST."""
    import eccodes
    h = eccodes.codes_new_from_message(contenido)
    try:
        ni, nj = eccodes.codes_get(h, 'Ni'), eccodes.codes_get(h, 'Nj')
        assert (eccodes.codes_get(h, 'longitudeOfFirstGridPointInDegrees'), eccodes.codes_get(h, 'latitudeOfFirstGridPointInDegrees'),
                eccodes.codes_get(h, 'jScansPositively')) == (239.95, -60.05, 1), 'MERGE: cambió la grilla'
        f = datetime.strptime(str(eccodes.codes_get(h, 'dataDate')), '%Y%m%d').date()
        v = eccodes.codes_get_values(h).reshape(nj, ni)
        v = np.where(v >= 9999, np.nan, v)
    finally:
        eccodes.codes_release(h)
    return f, v[_j0:_j1 + 1, _i0:_i1 + 1][::-1].astype('float32')


def _guardar_grilla(f, g):
    d = GRILLAS / 'merge' / str(f.year); d.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(d / f'MERGE_{f:%Y%m%d}.npz', mm=g, lons=MERGE_LONS, lats=MERGE_LATS)


def _agregar(filas):
    D = pd.DataFrame(filas)
    if SERIE.exists():
        D = pd.concat([pd.read_csv(SERIE), D]).drop_duplicates(['fecha', 'subcuenca'], keep='last')
    D.sort_values(['fecha', 'subcuenca']).to_csv(SERIE, index=False, float_format='%.2f')


def historia(tar):
    """Carga MERGE desde el paquete MERGE_NEW_1998_2024.tar.gz (un solo archivo, leído en orden)."""
    LL.mkdir(parents=True, exist_ok=True); P = pesos(MERGE_LONS, MERGE_LATS, MERGE_RES); filas = []; n = 0
    with tarfile.open(tar, 'r|gz') as t:
        for m in t:
            if not re.search(r'MERGE_CPTEC_\d{8}\.grib2$', m.name): continue
            f, g = leer_merge(t.extractfile(m).read()); _guardar_grilla(f, g)
            filas += [dict(fecha=f.isoformat(), subcuenca=k, mm=v) for k, v in promedio(g, P).items()]; n += 1
            if n % 365 == 0: print(f'  MERGE historia: {n} días (último {f})', flush=True); _agregar(filas); filas = []
    _agregar(filas); print(f'MERGE historia: {n} días cargados')


def actualizar_merge(max_dias=MAX_DIAS, pausa=1.0):
    LL.mkdir(parents=True, exist_ok=True)
    if not SERIE.exists():   # nunca bajar la historia de a un día: primero --historia con el paquete de CPTEC
        print('lluvia MERGE: AVISO falta data/lluvia/merge_diaria.csv (correr --historia)'); return
    ult = pd.to_datetime(pd.read_csv(SERIE, usecols=['fecha']).fecha).max().date()
    hoy = datetime.now(timezone.utc).date(); P = None; filas = []; f = ult
    for _ in range(max_dias):
        f = f + timedelta(days=1)
        if f > hoy: break
        r = requests.get(MERGE_URL.format(y=f.year, m=f.month, d=f.day), headers=UA, timeout=120)
        if r.status_code == 404: break   # todavía no publicado
        r.raise_for_status()
        fg, g = leer_merge(r.content); assert fg == f, f'MERGE: el archivo de {f} dice {fg}'
        _guardar_grilla(f, g); P = P or pesos(MERGE_LONS, MERGE_LATS, MERGE_RES)
        filas += [dict(fecha=f.isoformat(), subcuenca=k, mm=v) for k, v in promedio(g, P).items()]
        time.sleep(pausa)
    if filas: _agregar(filas)
    print(f'lluvia MERGE: {len(filas) // 4} días nuevos; último dato {pd.read_csv(SERIE).fecha.max()}')


def acumulados():
    D = pd.read_csv(SERIE, parse_dates=['fecha']).pivot(index='fecha', columns='subcuenca', values='mm').asfreq('D')
    fin = D.dropna(how='all').index.max(); out = {}
    for k in ORDEN:
        s = D[k]; o = {}
        for n in (7, 14):
            acc = s.rolling(n, min_periods=n).sum()
            v = acc.get(fin)
            base = acc[(acc.index.year >= BASE[0]) & (acc.index.year <= BASE[1]) & (acc.index.month == fin.month) & (acc.index.day == fin.day)].dropna()
            o[f'mm_{n}d'] = None if pd.isna(v) else round(float(v), 1)
            o[f'normal_{n}d'] = round(float(base.median()), 1) if len(base) else None
            o[f'percentil_{n}d'] = None if pd.isna(v) or not len(base) else int(round(100 * (base < v).mean()))
            o[f'anios_base_{n}d'] = len(base)
        out[k] = o
    return fin.date(), out


# ---------- CHIRPS3-GEFS ----------
def _leer_gefs(f):
    import rasterio
    from rasterio.windows import from_bounds
    os.environ.setdefault('GDAL_HTTP_USERAGENT', UA['User-Agent'])
    os.environ.setdefault('CPL_VSIL_CURL_ALLOWED_EXTENSIONS', '.tif'); os.environ.setdefault('GDAL_DISABLE_READDIR_ON_OPEN', 'EMPTY_DIR')
    url = lambda t, a: '/vsicurl/' + GEFS_URL.format(t=t, a=a, y=f.year, m=f.month, d=f.day)
    with rasterio.open(url('data', '')) as r:
        w = from_bounds(*BBOX, transform=r.transform).round_offsets().round_lengths()
        dat = r.read(1, window=w).astype('float64'); tr = r.window_transform(w)
    with rasterio.open(url('anom', 'anom_')) as q:
        an = q.read(1, window=w).astype('float64')
    res = tr.a; lons = tr.c + res * (np.arange(dat.shape[1]) + 0.5); lats = tr.f - res * (np.arange(dat.shape[0]) + 0.5)
    dat[dat < 0] = np.nan; an[~np.isfinite(dat)] = np.nan
    return dat, dat - an, lons, lats, res


def actualizar_gefs():
    LL.mkdir(parents=True, exist_ok=True)
    G = pd.read_csv(GEFS) if GEFS.exists() else pd.DataFrame(columns=['emision'])
    hoy = datetime.now(timezone.utc).date()
    for f in (hoy, hoy - timedelta(days=1), hoy - timedelta(days=2)):
        if f.isoformat() in set(G.emision.astype(str)): print(f'lluvia GEFS: emisión {f} ya guardada'); return
        r = requests.head(GEFS_URL.format(t='anom', a='anom_', y=f.year, m=f.month, d=f.day), headers=UA, timeout=60)
        if r.status_code != 200: continue   # esa emisión todavía no está completa: probar la anterior
        dat, normal, lons, lats, res = _leer_gefs(f); P = pesos(lons, lats, res, k=5)
        m, n = promedio(dat, P), promedio(normal, P)
        d = GRILLAS / 'gefs'; d.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(d / f'c3g_10d_{f:%Y%m%d}.npz', mm=dat.astype('float32'), normal=normal.astype('float32'), lons=lons, lats=lats)
        ahora = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
        filas = [dict(emision=f.isoformat(), desde=f.isoformat(), hasta=(f + timedelta(days=9)).isoformat(), subcuenca=k,
                      mm_10d=round(m[k], 1), normal_10d=round(n[k], 1), leido_utc=ahora) for k in ORDEN]
        pd.concat([G, pd.DataFrame(filas)]).to_csv(GEFS, index=False)
        print(f'lluvia GEFS: emisión {f} guardada (incremental {m["incremental"]:.0f} mm, normal {n["incremental"]:.0f})'); return
    print('lluvia GEFS: AVISO ninguna emisión de los últimos 3 días está publicada')


def exportar():
    fin, acc = acumulados()
    G = pd.read_csv(GEFS); e = G.emision.max(); g = G[G.emision == e].set_index('subcuenca')
    out = dict(aviso='Dato de lluvia, no pronóstico del nivel; el modelo publicado no usa lluvia.',
               observada=dict(fuente='MERGE (CPTEC/INPE)', url='https://ftp.cptec.inpe.br/modelos/tempo/MERGE/GPM/DAILY/', hasta=fin.isoformat(),
                              base=f'{BASE[0]}–{BASE[1]}', subcuencas=acc),
               pronosticada=dict(fuente='CHIRPS3-GEFS (CHC, UCSB)', url='https://data.chc.ucsb.edu/products/CHIRPS-GEFS/v3/', emision=e,
                                 desde=g.desde.iloc[0], hasta=g.hasta.iloc[0], normal='climatología del CHC (período no documentado)',
                                 subcuencas={k: dict(mm_10d=float(g.loc[k, 'mm_10d']), normal_10d=float(g.loc[k, 'normal_10d'])) for k in ORDEN}),
               nombres=NOMBRE, areas_km2={k: v for k, v in _areas().items()})
    SALIDA.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'lluvia: {SALIDA.name} (observada hasta {fin}, pronóstico emitido {e})')


def _areas():
    d = json.loads(SUBC.read_text(encoding='utf-8')); a = {f['properties']['subcuenca']: f['properties']['area_km2'] for f in d['features']}
    a['incremental'] = a['incremental_este'] + a['incremental_oeste']; return a


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('--historia'); a = ap.parse_args(argv if argv is not None else [])
    if a.historia: historia(a.historia); return
    actualizar_merge(); actualizar_gefs(); exportar()


if __name__ == '__main__':
    import sys
    main(sys.argv[1:])
