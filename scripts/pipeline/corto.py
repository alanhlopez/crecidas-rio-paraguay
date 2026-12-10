# corto.py — completa el nivel observado en la proyección experimental CONGELADA (data/processed/corto_proyeccion.json).
# La proyección (prediccion, p05–p95) no se toca. Solo se reescribe 'observado' de las fechas posteriores a la emisión con lo
# que publicó la DMH; si la DMH corrige un día, se corrige acá también. Un día sin dato queda en null (faltante), nunca interpolado.
import json

import pandas as pd

from pipeline.rutas import ASU, PROC

ARCHIVO = PROC / 'corto_proyeccion.json'
CAMPOS_PROY = ('prediccion', 'p05', 'p20', 'p80', 'p95')


def main():
    C = json.load(open(ARCHIVO))
    antes = json.dumps([[r.get(k) for k in CAMPOS_PROY] for r in C['rows']])
    raw = pd.read_csv(ASU, parse_dates=['fecha']).set_index('fecha').nivel_m
    raw = raw[~raw.index.duplicated(keep='last')]
    emision = next(r['fecha'] for r in C['rows'] if r['dia'] == 0)
    nuevos = []
    for r in C['rows']:
        if r['dia'] <= 0: continue
        v = raw.get(pd.Timestamp(r['fecha']))
        val = None if v is None or pd.isna(v) else round(float(v), 2)
        if val != r['observado'] and val is not None: nuevos.append((r['fecha'], val, r['prediccion']))
        r['observado'] = val
    assert json.dumps([[r.get(k) for k in CAMPOS_PROY] for r in C['rows']]) == antes, 'corto.py no debe modificar la proyección congelada'
    d = pd.Timestamp(emision)
    seg = {"label": "Seguimiento", "value": f"La proyección se emitió con datos hasta el {d.day}/{d.month}/{d.year} y no se recalcula: los niveles registrados después se agregan como 'observado' para comparar."}
    C['meta'] = [m for m in C['meta'] if m['label'] != 'Seguimiento'] + [seg]
    json.dump(C, open(ARCHIVO, 'w'), ensure_ascii=False)
    for f, o, p in nuevos: print(f'corto: {f} observado {o:.2f} m (proyectado {p:.2f} m, diferencia {o - p:+.2f} m)')
    if not nuevos: print('corto: sin observados nuevos')


if __name__ == '__main__':
    main()
