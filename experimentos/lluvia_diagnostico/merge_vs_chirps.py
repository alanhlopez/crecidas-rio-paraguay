"""MERGE contra CHIRPS v2.0, lluvia anual media 2001–2020, con los MISMOS polígonos de data/lluvia/subcuencas.geojson y el
mismo promedio (fracción de celda × cos(lat)) que scripts/pipeline/lluvia.py. Solo informe: no cambia nada del pipeline.
CHIRPS: global_annual/tifs/chirps-v2.0.AAAA.tif (0,05°): un pedido por año con 30 s de pausa; se guarda solo el recorte
(CHIRPS_CACHE, fuera del repo). La lectura parcial remota hacía muchos pedidos chicos y el CHC respondió 429.
Uso: python experimentos/lluvia_diagnostico/merge_vs_chirps.py
"""
import os, sys, time
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT / 'scripts'))
from pipeline import lluvia as L
import rasterio, requests
from rasterio.windows import from_bounds

URL = 'https://data.chc.ucsb.edu/products/CHIRPS/v2.0/global_annual/tifs/chirps-v2.0.{y}.tif'
ANIOS = range(2001, 2021)
OUT = Path(__file__).parent / 'resultados'; OUT.mkdir(exist_ok=True)
CACHE = Path(os.environ.get('CHIRPS_CACHE', '/tmp/chirps_anual_recortes')); CACHE.mkdir(parents=True, exist_ok=True)


def recorte(y):
    """Un pedido por año (archivo entero, ~57 MB): se recorta la caja de la cuenca, se guarda el recorte y se borra el resto."""
    c = CACHE / f'chirps_{y}.npz'
    if c.exists(): z = np.load(c); return z['mm'], z['lons'], z['lats'], float(z['res'])
    tmp = CACHE / f'tmp_{y}.tif'
    for intento in range(4):
        r = requests.get(URL.format(y=y), headers=L.UA, timeout=600, stream=True)
        if r.status_code == 429: time.sleep(120 * (intento + 1)); continue
        r.raise_for_status()
        with open(tmp, 'wb') as fh:
            for ch in r.iter_content(1 << 20): fh.write(ch)
        break
    else:
        raise RuntimeError(f'CHIRPS {y}: 429 persistente')
    with rasterio.open(tmp) as r:
        w = from_bounds(*L.BBOX, transform=r.transform).round_offsets().round_lengths()
        a = r.read(1, window=w).astype('float64'); tr = r.window_transform(w); nd = r.nodata
    tmp.unlink()
    a[(a < 0) | (a == nd)] = np.nan
    res = tr.a; lons = tr.c + res * (np.arange(a.shape[1]) + 0.5); lats = tr.f - res * (np.arange(a.shape[0]) + 0.5)
    np.savez_compressed(c, mm=a, lons=lons, lats=lats, res=res); time.sleep(30)
    return a, lons, lats, res


filas = []; P = None
for y in ANIOS:
    a, lons, lats, res = recorte(y)
    if P is None: P = L.pesos(lons, lats, res, k=5)
    for k, v in L.promedio(a, P).items(): filas.append(dict(anio=y, subcuenca=k, fuente='CHIRPS v2.0', mm=v))
    print(y, end=' ', flush=True)
M = pd.read_csv(L.SERIE, parse_dates=['fecha']); M = M[M.fecha.dt.year.isin(ANIOS)]
n = M.groupby([M.fecha.dt.year, 'subcuenca']).mm.agg(['sum', 'count']).reset_index().rename(columns={'fecha': 'anio'})
assert (n['count'] >= 365).all(), 'MERGE: faltan días'
filas += [dict(anio=r.anio, subcuenca=r.subcuenca, fuente='MERGE', mm=r['sum']) for _, r in n.iterrows()]
D = pd.DataFrame(filas); D.to_csv(OUT / 'merge_vs_chirps_anual.csv', index=False, float_format='%.1f')
T = D.pivot_table(index=['subcuenca', 'anio'], columns='fuente', values='mm')
R = T.groupby('subcuenca').agg(chirps_mm=('CHIRPS v2.0', 'mean'), merge_mm=('MERGE', 'mean'))
R['dif_mm'] = R.merge_mm - R.chirps_mm; R['dif_pct'] = 100 * R.dif_mm / R.chirps_mm
R['corr_anual'] = [T.loc[k].corr().iloc[0, 1] for k in R.index]
R['anios_merge_menor'] = [(T.loc[k]['MERGE'] < T.loc[k]['CHIRPS v2.0']).sum() for k in R.index]
R = R.loc[L.ORDEN]; R.round(2).to_csv(OUT / 'merge_vs_chirps_resumen.csv')
print(); print(R.round(2).to_string())
