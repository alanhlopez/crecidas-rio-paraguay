# actualizar.py — corre toda la cadena diaria y deja web/data/ al día.
# Uso: python -m pipeline.actualizar
#
# Orden: corrientes → ev → prep → build_proy → cuenca → corto (observado de la proyección congelada) → copia a web/data/.
# Los pasos se importan recién al ejecutarse porque proy.py lee los datos al importarse.
# Archivos ESTÁTICOS (resultado de método; no se regeneran acá): backtest.csv, bandas_todas.csv, temporadas.csv, calibracion.csv,
# bt_v2.csv, bt_v3.csv, corto_indicadores.csv, corto_metricas.csv, corto_prueba.csv, terreno_asuncion.json.
import argparse
import importlib
import json
import shutil
import sys
import time

from pipeline.rutas import PROC, WEB, WEB_DATA

PASOS = ['pipeline.corrientes', 'pipeline.ev', 'pipeline.prep', 'pipeline.build_proy', 'pipeline.cuenca', 'pipeline.corto']


def copiar_web():
    cfg = json.load(open(WEB / 'datasets.json'))
    cambiados = []
    for f in sorted(set(cfg.values())):
        src, dst = PROC / f, WEB_DATA / f
        if not src.exists():
            raise FileNotFoundError(f'datasets.json pide {f} y no está en data/processed')
        if not dst.exists() or src.read_bytes() != dst.read_bytes():
            shutil.copyfile(src, dst); cambiados.append(f)
    print('web/data: ' + (', '.join(cambiados) if cambiados else 'sin cambios'))
    return cambiados


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.parse_args(argv)
    for nombre in PASOS:
        t = time.time()
        mod = importlib.import_module(nombre)
        mod.main()
        print(f'  [{nombre} {time.time() - t:.1f} s]')
    copiar_web()


if __name__ == '__main__':
    sys.exit(main())
