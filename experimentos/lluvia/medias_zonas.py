"""Lluvia diaria media por zona (mm) a partir de los recortes de CHIRPS v2.0 a 0,25°.

Peso de cada celda = fracción de la celda dentro de la zona (rasterizando a 1/20 de celda) × cos(latitud).
Salida: SALIDA/<zona>.csv con columnas fecha, mm, version ('final' o 'prelim').
Se usa la final donde existe y la preliminar solo para los días posteriores.
Además, en APARTE/prelim_vs_final.csv deja las dos versiones lado a lado (2015+) para medir su diferencia.

Uso: python experimentos/lluvia/medias_zonas.py RECORTES ZONAS.geojson SALIDA APARTE
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import geopandas as gpd
import xarray as xr
from rasterio.features import rasterize
from rasterio.transform import from_origin

SUB = 20


def pesos(lat, lon, zonas):
    """{zona: matriz (lat, lon) de pesos que suman 1}."""
    d = float(abs(lon[1] - lon[0]))
    norte = float(lat.max()) + d / 2
    oeste = float(lon.min()) - d / 2
    n_lat, n_lon = len(lat), len(lon)
    tr = from_origin(oeste, norte, d / SUB, d / SUB)
    res = {}
    for _, z in zonas.iterrows():
        fino = rasterize([(z.geometry, 1)], out_shape=(n_lat * SUB, n_lon * SUB), transform=tr, dtype='uint8')
        frac = fino.reshape(n_lat, SUB, n_lon, SUB).mean(axis=(1, 3))  # filas de norte a sur
        lat_ns = np.sort(np.asarray(lat))[::-1]
        w = frac * np.cos(np.deg2rad(lat_ns))[:, None]
        if np.asarray(lat)[0] < np.asarray(lat)[-1]:  # la grilla va de sur a norte
            w = w[::-1]
        res[z.zona] = w / w.sum()
    return res


def series(archivos, zonas):
    out = []
    for f in archivos:
        with xr.open_dataset(f) as d:
            p = d.precip.load()
        w = pesos(p.latitude.values, p.longitude.values, zonas)
        v = p.values
        df = pd.DataFrame({z: np.nansum(v * wz[None], axis=(1, 2)) / np.nansum(np.where(np.isnan(v), 0, 1) * wz[None], axis=(1, 2))
                           for z, wz in w.items()}, index=pd.to_datetime(p.time.values).normalize())
        df = df[~np.isnan(v).all(axis=(1, 2))]  # días sin publicar vienen enteros como NaN
        out.append(df)
    return pd.concat(out).sort_index()


def main(recortes, zonas, salida, aparte):
    recortes, salida, aparte = Path(recortes), Path(salida), Path(aparte)
    zonas = gpd.read_file(zonas)
    fin = series(sorted((recortes / 'final').glob('*.nc')), zonas)
    pre = series(sorted((recortes / 'prelim').glob('*.nc')), zonas)
    fin = fin[~fin.index.duplicated()]
    pre = pre[~pre.index.duplicated()]
    print(f'final: {fin.index.min().date()} → {fin.index.max().date()} ({len(fin)} días)')
    print(f'prelim: {pre.index.min().date()} → {pre.index.max().date()} ({len(pre)} días)')
    salida.mkdir(parents=True, exist_ok=True)
    aparte.mkdir(parents=True, exist_ok=True)
    extra = pre[pre.index > fin.index.max()]
    for z in zonas.zona:
        s = pd.concat([pd.DataFrame({'mm': fin[z], 'version': 'final'}), pd.DataFrame({'mm': extra[z], 'version': 'prelim'})])
        s.index.name = 'fecha'
        s.round(2).to_csv(salida / f'{z}.csv', date_format='%Y-%m-%d')
    comun = fin.index.intersection(pre.index)
    pd.concat({'final': fin.loc[comun], 'prelim': pre.loc[comun]}, axis=1).round(3).to_csv(aparte / 'prelim_vs_final.csv')


if __name__ == '__main__':
    main(*sys.argv[1:])
