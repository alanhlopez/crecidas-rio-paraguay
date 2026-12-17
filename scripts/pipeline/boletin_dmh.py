# boletin_dmh.py — publica en la web el último "Boletín de pronóstico hidrológico subestacional río Paraguay" de la DMH (lo baja y
# lee pipeline/descargar_dmh_pronosticos.py en data/raw/dmh_pronosticos/subestacional/). Paso NO bloqueante.
# La web lo usa solo si pasa estos controles; si no, AVISO y queda publicado el anterior, con su fecha:
#   - fechas: la emisión y el horizonte se leyeron, y hay 7 valores diarios por puerto (del día siguiente a la emisión en adelante);
#   - puertos: están Asunción, Concepción, Vallemí, Alberdi y Pilar;
#   - niveles actuales: el "nivel actual" del boletín es igual al dato de la DMH de ese día en nuestra serie (±0,5 cm);
#   - umbrales: los que trae (puede faltar alguno; no se estima) van en orden creciente.
# Salida: data/processed/dmh_boletin.json. La página lo muestra como referencia oficial aparte, sin comparar aciertos con el modelo,
# y lo saca si tiene más de 7 días.
import json
from datetime import date, timedelta

import pandas as pd

from pipeline.ciudades import CIUDADES, serie as serie_ciudad
from pipeline.rutas import ASU, PROC, ROOT

SUB = ROOT / 'data' / 'raw' / 'dmh_pronosticos' / 'subestacional'
SALIDA = PROC / 'dmh_boletin.json'
CLAVE = {'Asunción': 'asuncion', 'Concepción': 'concepcion', 'Vallemí': 'vallemi', 'Alberdi': 'alberdi', 'Pilar': 'pilar'}


def nivel_dmh(k, f):
    if k == 'asuncion':
        s = pd.read_csv(ASU, parse_dates=['fecha']).groupby('fecha').nivel_m.last()
    else:
        s = serie_ciudad(CIUDADES[k])
    v = s.get(pd.Timestamp(f)); return None if v is None or pd.isna(v) else round(float(v), 2)


def controles(B):
    malos = []
    emi = date.fromisoformat(B['emision'])
    if date.fromisoformat(B['hasta']) != emi + timedelta(days=7): malos.append(f"el horizonte ({B['hasta']}) no es de 7 días")
    for p, k in CLAVE.items():
        x = B['puertos'].get(p)
        if not x: malos.append(f'falta {p}'); continue
        if not x.get('diario') or len(x['diario']) != 7: malos.append(f'{p}: no tiene los 7 valores diarios')
        d = nivel_dmh(k, emi)
        if d is None: malos.append(f'{p}: todavía no está el dato de la DMH del {emi:%d/%m} para comparar')
        elif abs(d - x['nivel_actual_m']) > 0.005: malos.append(f"{p}: el boletín dice {x['nivel_actual_m']} m y la DMH {d} m el {emi:%d/%m}")
        u = [x['umbrales'][q] for q in ('P85', 'P90', 'P95', 'P99') if x['umbrales'][q] is not None]
        if u != sorted(u): malos.append(f'{p}: umbrales fuera de orden {x["umbrales"]}')
    return malos


def main():
    arch = sorted(SUB.glob('*.json')) if SUB.exists() else []
    if not arch: print('boletin_dmh: no hay boletines subestacionales guardados'); return
    B = json.load(open(arch[-1]))
    previo = json.load(open(SALIDA)) if SALIDA.exists() else None
    if previo and previo['emision'] >= B['emision']: print(f"boletin_dmh: la web ya usa el boletín del {previo['emision']}"); return
    malos = controles(B)
    if malos:
        print(f"boletin_dmh: AVISO el boletín del {B['emision']} no pasa los controles ({'; '.join(malos)}); "
              + (f"queda el del {previo['emision']}" if previo else 'la web no muestra ninguno')); return
    out = dict(documento=B['documento'], url=B.get('url'), emision=B['emision'], hasta=B['hasta'], nota=B.get('nota'),
               puertos={CLAVE.get(p, p): dict(x, nombre=p) for p, x in B['puertos'].items()})
    json.dump(out, open(SALIDA, 'w'), ensure_ascii=False, indent=1)
    print(f"boletin_dmh: la web usa el boletín del {B['emision']} (Asunción {B['puertos']['Asunción']['pronostico_7d_m']} m al {B['hasta']})")


if __name__ == '__main__':
    main()
