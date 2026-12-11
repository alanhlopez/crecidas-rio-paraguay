# control_lumajava.py — controles de la fuente secundaria Lumajava (no modifica ninguna serie).
#   1. Misma estación en DMH, ANA o INA (Prefectura): diferencia día por día (Lumajava − nuestra fuente, cm). 'sistematica' = la mediana de la
#      diferencia supera 2 cm en valor absoluto con 5 días o más en común (puede ser otra escala u otra hora de lectura).
#      ANA telemetría es promedio diario; Lumajava es la lectura de las 07:00: no se espera que coincidan al centímetro.
#   2. Gráfico vs. tabla de Lumajava en los días que están en los dos.
#   3. Variación publicada que no cierra con la diferencia de niveles de la misma tabla.
#   4. Marcas de calidad (las filas se guardan igual en data/raw; solo no se usan en gráficos ni comparaciones):
#      - repetido: mismo nivel que el día anterior con la MISMA variación publicada distinta de cero (dato viejo copiado;
#        un nivel repetido con E es un río estacionado y no se marca).
#      - salto: el cambio diario no cierra con la variación publicada y supera K_SALTO veces la variación típica de la
#        estación (mediana de |variación|, mínimo 3 cm). No se marca el día que sigue a un repetido (el nivel se pone al día)
#        ni el día en que el nivel vuelve después de un pico (se marca solo el pico).
# Escribe data/processed/lumajava_control.csv (resumen por estación), lumajava_control_diario.csv (cada día comparado) y
# lumajava_series.csv (tabla + puntos del gráfico que no están en la tabla, con la marca de calidad).
# Uso: python -m pipeline.control_lumajava
import pandas as pd

from pipeline.descargar_dmh import ESTACIONES as DMH
from pipeline.rutas import ASU, PROC, RAW, estacion

DIR = RAW / 'lumajava'
K_SALTO = 3


def calidad(t):
    """t: tabla de una estación (fecha, nivel_m, var_cm, var_cierra). Devuelve una Serie con '', 'repetido' o 'salto'."""
    t = t.set_index('fecha').asfreq('D')
    v = pd.to_numeric(t.var_cm, errors='coerce'); d = (t.nivel_m.astype(float).diff() * 100).round(0)
    tip = max(3, v.abs().median())
    rep = (t.nivel_m == t.nivel_m.shift()) & (v == v.shift()) & (v != 0)
    sal = (t.var_cierra == 'no') & (d.abs() > K_SALTO * tip) & ~rep.shift(fill_value=False)
    sal = sal & ~(sal.shift(fill_value=False) & (d * d.shift() < 0))
    q = pd.Series('', index=t.index); q[sal] = 'salto'; q[rep] = 'repetido'
    return q[t.nivel_m.notna()]


def serie_nuestra(dmh, ana, ina=''):
    if ina:
        from pipeline.descargar_ina import SERIES, archivo
        f = archivo(int(ina))
        if not f.exists(): return None, None
        d = pd.read_csv(f, parse_dates=['fecha'])
        return pd.Series(d.nivel_m.values, index=d.fecha), f'INA (Prefectura) serie {ina}'
    if dmh in DMH:
        f, u = DMH[dmh][1], DMH[dmh][2]; fuente = f'DMH {dmh}'
    elif dmh:
        f, u = RAW / dmh, 'cm'; fuente = f'DMH (archivo {dmh}, no se actualiza a diario)'
    elif ana and ana[:8].isdigit() and 'histórica' not in ana:
        f, u = estacion(ana[:8]), 'cm'; fuente = f'ANA {ana[:8]}'
    else:
        return None, None
    d = pd.read_csv(f, parse_dates=['fecha'])
    s = (d.nivel_m if u == 'm' else d.nivel_cm / 100)
    return pd.Series(s.values, index=d.fecha).groupby(level=0).mean(), fuente


def main():
    meta = pd.read_csv(DIR / 'estaciones.csv', dtype=str, keep_default_na=False)
    res, diario, series = [], [], []
    for _, m in meta.iterrows():
        t = pd.read_csv(DIR / f'{m.slug}.csv', parse_dates=['fecha'], keep_default_na=False)
        g = pd.read_csv(DIR / f'{m.slug}_grafico.csv', parse_dates=['fecha'])
        q = calidad(t)
        Ltodo = t.set_index('fecha').nivel_m.astype(float)
        L = Ltodo[q.reindex(Ltodo.index) == '']                      # sin filas marcadas
        if (DIR / 'portada.csv').exists():                           # valor del día de la portada (fechas que no están en la tabla)
            P = pd.read_csv(DIR / 'portada.csv', parse_dates=['fecha'])
            P = P[(P.estacion == m.slug) & ~P.fecha.isin(Ltodo.index)].set_index('fecha').nivel_m.astype(float)
            series += [dict(estacion=m.slug, fecha=f'{k:%Y-%m-%d}', nivel_m=v, origen='portada', calidad='') for k, v in P.items()]
            L = pd.concat([L, P]).sort_index()
        solo_g = g[~g.fecha.isin(t.fecha)]
        series += [dict(estacion=m.slug, fecha=f'{k:%Y-%m-%d}', nivel_m=v, origen='tabla', calidad=q.get(k, '')) for k, v in Ltodo.items()]
        series += [dict(estacion=m.slug, fecha=f'{r.fecha:%Y-%m-%d}', nivel_m=r.nivel_m, origen='grafico', calidad='') for r in solo_g.itertuples()]
        fila = dict(estacion=m.slug, pais=m.pais, rio=m.rio, dias_tabla=len(t), repetidos=int((q == 'repetido').sum()),
                    saltos=int((q == 'salto').sum()),
                    var_no_cierra=int((t.var_cierra == 'no').sum()), var_controladas=int(t.var_cierra.isin(['si', 'no']).sum()))
        gg = g.set_index('fecha').nivel_m.reindex(Ltodo.index).dropna()
        dg = ((gg - Ltodo.reindex(gg.index)) * 100).round(0)
        fila.update(grafico_vs_tabla_dias=len(dg), grafico_vs_tabla_distintos=int((dg != 0).sum()))
        nuestra, fuente = serie_nuestra(m.dmh, m.ana, m.get('ina', ''))
        if nuestra is not None:
            d = ((L - nuestra.reindex(L.index)) * 100).dropna().round(1)
            fila.update(comparada_con=fuente, dias_comunes=len(d), dif_mediana_cm=d.median() if len(d) else None,
                        dif_min_cm=d.min() if len(d) else None, dif_max_cm=d.max() if len(d) else None,
                        dias_dif_mayor_2cm=int((d.abs() > 2).sum()),
                        sistematica=bool(len(d) >= 5 and abs(d.median()) > 2))
            diario += [dict(estacion=m.slug, fecha=f'{k:%Y-%m-%d}', lumajava_m=L[k], nuestra_m=round(nuestra[k], 3), dif_cm=v,
                            comparada_con=fuente) for k, v in d.items()]
        res.append(fila)
    R = pd.DataFrame(res)
    R.to_csv(PROC / 'lumajava_control.csv', index=False)
    pd.DataFrame(diario).to_csv(PROC / 'lumajava_control_diario.csv', index=False)
    pd.DataFrame(series).sort_values(['estacion', 'fecha']).to_csv(PROC / 'lumajava_series.csv', index=False)
    print(f"lumajava: control {len(R)} estaciones; marcadas {int(R.repetidos.sum())} repetidas y {int(R.saltos.sum())} saltos")
    for _, r in R[R.get('sistematica', pd.Series(False, index=R.index)).fillna(False).astype(bool)].iterrows():
        print(f"lumajava: AVISO {r.estacion} difiere en forma sistemática de {r.comparada_con}: mediana {r.dif_mediana_cm:+.0f} cm")
    return R


if __name__ == '__main__':
    pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30); pd.set_option('display.max_rows', 60)
    print(main().to_string(index=False))
