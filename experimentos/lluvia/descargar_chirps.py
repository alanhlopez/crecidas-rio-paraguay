"""Baja CHIRPS v2.0 diaria a 0,25° del CHC (UCSB), recorta la caja de la cuenca y borra el archivo global.

- final:  global_daily/netcdf/p25/chirps-v2.0.AAAA.days_p25.nc (un archivo por año, ~81 MB)
- prelim: prelim/global_daily/netcdf/p25/chirps-v2.0.AAAA.MM.days_p25.nc (un archivo por mes, desde 2015)

Cada recorte se guarda comprimido en DESTINO/{final,prelim}/; si ya existe, no se vuelve a bajar
(salvo los del año/mes en curso, que se actualizan). Uso:
    python experimentos/lluvia/descargar_chirps.py DESTINO [--desde 1981] [--prelim-desde 2015-01]
"""
import argparse, datetime as dt, os, sys, time, urllib.request
from pathlib import Path
import xarray as xr

CHC = 'https://data.chc.ucsb.edu/products/CHIRPS/v2.0'
CAJA = dict(longitude=slice(-68, -43), latitude=slice(-28.5, -13.5))  # cuenca del Paraguay + Paraná hasta Corrientes


def bajar(url, tmp, intentos=4):
    for i in range(intentos):
        try:
            urllib.request.urlretrieve(url, tmp)
            return True
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return False
            err = e
        except Exception as e:  # noqa: BLE001 — corte de red: reintentar
            err = e
        time.sleep(10 * (i + 1))
    raise RuntimeError(f'no se pudo bajar {url}: {err}')


def recortar(url, salida, tmp):
    t0 = time.time()
    if not bajar(url, tmp):
        print(f'  no existe: {url}', flush=True)
        return
    with xr.open_dataset(tmp) as d:
        r = d.precip.sel(**CAJA).load()
    r.to_dataset(name='precip').to_netcdf(salida, encoding={'precip': {'zlib': True, 'complevel': 5}})
    os.remove(tmp)
    print(f'  {salida.name}: {r.sizes["time"]} días, {salida.stat().st_size/1e6:.1f} MB, {time.time()-t0:.0f} s', flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('destino', type=Path)
    ap.add_argument('--desde', type=int, default=1981)
    ap.add_argument('--prelim-desde', default='2015-01')
    a = ap.parse_args()
    hoy = dt.date.today()
    tmp = a.destino / 'global.tmp.nc'
    for sub in ('final', 'prelim'):
        (a.destino / sub).mkdir(parents=True, exist_ok=True)
    for y in range(a.desde, hoy.year + 1):
        sal = a.destino / 'final' / f'{y}.nc'
        if sal.exists() and y < hoy.year:
            continue
        recortar(f'{CHC}/global_daily/netcdf/p25/chirps-v2.0.{y}.days_p25.nc', sal, tmp)
    y, m = map(int, a.prelim_desde.split('-'))
    while (y, m) <= (hoy.year, hoy.month):
        sal = a.destino / 'prelim' / f'{y}-{m:02d}.nc'
        if not sal.exists() or (y, m) >= ((hoy - dt.timedelta(days=62)).year, (hoy - dt.timedelta(days=62)).month):
            recortar(f'{CHC}/prelim/global_daily/netcdf/p25/chirps-v2.0.{y}.{m:02d}.days_p25.nc', sal, tmp)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


if __name__ == '__main__':
    sys.exit(main())
