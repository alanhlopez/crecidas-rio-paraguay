# saltos.py — ¿cambió el cero de alguna regla? Diferencia mediana anual de cada estación de la grilla de Cuenca contra una
# vecina del mismo río (o, si no hay, la más cercana aguas abajo). Un cambio de cero aparece como un escalón persistente en esa
# diferencia; un año muy húmedo o muy seco la mueve un año y vuelve.
# Escalón = mediana de la diferencia anual desde el año Y − mediana antes de Y (mínimo 3 años de cada lado, años con ≥200 días
# en común); se informa el Y con el escalón más grande y, para tener contra qué compararlo, la dispersión (rango intercuartil)
# de las diferencias anuales dentro de cada tramo. No hay un umbral automático: la tabla se mira junto con la serie anual.
# Uso: python experimentos/cuenca_escalas/saltos.py SALIDA_DIR
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from pipeline.cuenca import INFO, load  # noqa: E402

S = {code: load(fn) / 100 for fn, code, *_ in INFO}
NOM = {code: name for _, code, name, *_ in INFO}
# estación -> vecinas (código, desfase en días de la vecina; positivo = la vecina va antes, aguas arriba)
PARES = {
 '66010000': [('66070004', -2)], '66070004': [('66010000', 2), ('66120000', -3)], '66120000': [('66070004', 3)],
 '66600000': [('66120000', 0)], '66870000': [('66910000', 0)], '66910000': [('66870000', 0)],
 '66825000': [('66960008', -3)], '66960008': [('66825000', 3), ('67100000', -4)], '67005000': [('66960008', 2), ('67100000', -3)],
 '67024000': [('67100000', -2), ('66960008', 3)], '67100000': [('66960008', 4), ('67120000', -2)], '67120000': [('67100000', 2), ('67400000', -2)],
 '67400000': [('67120000', 2), ('2000086218', -3)], '2000086218': [('67400000', 3), ('2000086254', -1)], '2000086254': [('2000086218', 1), ('67900000', -1)],
 '67900000': [('2000086254', 1), ('2000086252', -1)], '2000086252': [('67900000', 1), ('68100000', 0)], '2000086261': [('2000086288', 0)],
 '2000086288': [('2000086258', 0), ('68100000', 0)], '2000086258': [('68100000', 0), ('2000086288', 0)], '68100000': [('2000086258', 0), ('2000086288', 0)]}


def anual(a, b, lag):
    d = (S[a] - S[b].shift(lag)).dropna()
    n = d.groupby(d.index.year).count(); m = d.groupby(d.index.year).median()
    return m[n >= 200]


def escalon(m):
    best = None
    ys = list(m.index)
    for i in range(3, len(ys) - 2):
        a, b = m.iloc[:i], m.iloc[i:]
        st = b.median() - a.median()
        if best is None or abs(st) > abs(best[1]): best = (ys[i], st, a.quantile(.75) - a.quantile(.25), b.quantile(.75) - b.quantile(.25), len(a), len(b))
    return best


def main(out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    rows, ser = [], []
    for code, vec in PARES.items():
        for v, lag in vec:
            m = anual(code, v, lag)
            for y, x in m.items(): ser.append(dict(estacion=NOM[code], vecina=NOM[v], anio=y, dif_mediana_m=round(x, 2)))
            if len(m) < 6:
                rows.append(dict(estacion=NOM[code], vecina=NOM[v], anios_comunes=len(m), nota='menos de 6 años en común')); continue
            y, st, i1, i2, n1, n2 = escalon(m)
            rows.append(dict(estacion=NOM[code], vecina=NOM[v], anios_comunes=len(m), desde=f'{m.index.min()}–{m.index.max()}', escalon_desde=y,
                             escalon_m=round(st, 2), riq_antes_m=round(i1, 2), riq_despues_m=round(i2, 2), anios_antes=n1, anios_despues=n2))
    R = pd.DataFrame(rows); R.to_csv(out / 'escalones.csv', index=False); pd.DataFrame(ser).to_csv(out / 'diferencias_anuales.csv', index=False)
    print(R.to_string(index=False))


if __name__ == '__main__':
    main(sys.argv[1])
