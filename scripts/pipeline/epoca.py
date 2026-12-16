# epoca.py — "¿Es normal este nivel para la época del año?" (sección Hoy). Se recalcula en la cadena diaria.
# Fuente: la serie diaria de Asunción de la DMH (data/raw/asuncion/nivel_rio_asuncion_1904_2026.csv), la misma de todo el sitio.
# Base de comparación: del 1/1/1904 al 31/8/2026 (sin la temporada actual, que empieza el 1/9/2026). Fija: la temporada en curso
# no entra nunca en la base, aunque pasen los meses.
# Eje: temporada de septiembre a agosto (365 posiciones, del 1/9 al 31/8), para que una crecida no se corte el 31/12.
#   - 29 de febrero: se deja afuera (de la base y de las líneas de cada temporada); el eje no tiene esa posición.
#   - Días sin dato: no se rellenan. Cada fecha del año usa solo los años con dato ese día (columna n_anios); las líneas de cada
#     temporada quedan cortadas donde falta el dato.
# Por fecha del año: percentiles 10, 50 (mediana) y 90 de los años de la base, máximo y año del máximo.
# Salidas: data/processed/epoca.csv (una fila por fecha del año, con la temporada 2026-27 y las de 1982-83, 2015-16 y 2018-19) y
#          data/processed/epoca_hoy.json (último dato contra la base de su fecha, con la frase que muestra la página; la
#          verifica estado.py, afirmación 'epoca-hoy').
import json

import numpy as np
import pandas as pd

from pipeline.rutas import ASU, PROC

FIN_BASE = pd.Timestamp('2026-08-31')
ACTUAL = 2026                       # temporada 2026-27 (1/9/2026 – 31/8/2027)
OTRAS = [1982, 2015, 2018]          # 1982-83, 2015-16 y 2018-19
MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']
# 365 fechas del año en orden de temporada (1/9 … 31/8), sin el 29/2
EJE = [d.strftime('%m-%d') for d in pd.date_range('2025-09-01', '2026-08-31')]
POS = {md: i for i, md in enumerate(EJE)}


def serie():
    s = pd.read_csv(ASU, parse_dates=['fecha']).set_index('fecha').nivel_m
    return s[~s.index.duplicated(keep='last')].sort_index().dropna()


def temporada(s, anio):
    """Valores de la temporada que empieza el 1/9 de `anio`, por posición del eje (sin 29/2)."""
    t = s[(s.index >= f'{anio}-09-01') & (s.index <= f'{anio + 1}-08-31')]
    t = t[~((t.index.month == 2) & (t.index.day == 29))]
    return pd.Series(t.values, index=[POS[d.strftime('%m-%d')] for d in t.index])


def fmt(v): return f'{v:.2f}'.replace('.', ',')


def frase_hoy(s, base):
    """Último dato contra los años de la base para esa fecha. Nunca dice 'récord histórico' a secas: siempre 'para esta fecha'."""
    f, v = s.index[-1], round(float(s.iloc[-1]), 2)
    md = f.strftime('%m-%d')
    b = base[base.index.strftime('%m-%d') == md]
    if md == '02-29' or b.empty:
        return dict(fecha=f.strftime('%Y-%m-%d'), nivel_m=v, frase=None, motivo='sin base para esta fecha')
    mx = b.max(); anio_mx = int(b.idxmax().year); desde = int(b.index.min().year)
    puesto = int((b.round(2) > v).sum()) + 1
    empate = bool((b.round(2) == v).any())
    if puesto == 1 and not empate:
        resto = f'Es el nivel más alto para esta fecha desde {desde}; el máximo anterior era {fmt(mx)} m, en {anio_mx}.'
    elif puesto == 1:
        resto = f'Iguala el nivel más alto para esta fecha desde {desde}: {fmt(mx)} m, en {anio_mx}.'
    else:
        resto = (f'Es el {puesto}.º nivel más alto para esta fecha entre los {len(b) + 1} años con dato desde {desde}; '
                 f'el máximo es {fmt(mx)} m, en {anio_mx}.')
    return dict(fecha=f.strftime('%Y-%m-%d'), nivel_m=v, puesto=puesto, empate=empate, anios_base=len(b), desde=desde,
                maximo_m=round(float(mx), 2), maximo_anio=anio_mx,
                frase=f'el río está en {fmt(v)} m. ' + resto)


def main():
    s = serie()
    base = s[s.index <= FIN_BASE]; base = base[~((base.index.month == 2) & (base.index.day == 29))]
    g = base.groupby(base.index.strftime('%m-%d'))
    filas = []
    for md in EJE:
        v = g.get_group(md)
        filas.append(dict(pos=POS[md], mes_dia=md, n_anios=len(v), p10_m=round(v.quantile(.1), 2), mediana_m=round(v.median(), 2),
                          p90_m=round(v.quantile(.9), 2), max_m=round(v.max(), 2), max_anio=int(v.idxmax().year)))
    E = pd.DataFrame(filas)
    for a in [ACTUAL] + OTRAS:
        t = temporada(s, a); E[f't{a}'] = E.pos.map(t).round(2)
    E.to_csv(PROC / 'epoca.csv', index=False)
    hoy = frase_hoy(s, base)
    hoy.update(base_desde=f'{base.index.min():%Y-%m-%d}', base_hasta=f'{FIN_BASE:%Y-%m-%d}',
               anios_por_fecha_min=int(E.n_anios.min()), anios_por_fecha_max=int(E.n_anios.max()))
    json.dump({'rows': [hoy]}, open(PROC / 'epoca_hoy.json', 'w'), ensure_ascii=False, indent=1)
    print(f"epoca: {hoy['fecha']} {hoy['nivel_m']} m → {hoy.get('frase')}")
    return hoy


if __name__ == '__main__':
    main()
