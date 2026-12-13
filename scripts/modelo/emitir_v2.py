# emitir_v2.py — emite la proyección experimental 1–30 días (modelo v2) con los datos disponibles hasta una fecha.
# Es la celda 11 del notebook (2026-12-09) pasada a script, sin cambios de método:
#   - modelo final: LightGBM por horizonte entrenado con todos los datos hasta `hasta`;
#   - bandas hasta el 13/12/2026: cuantiles 5/20/80/95 de los errores fuera de muestra de bt_v2.csv en subidas rápidas
#     (d10 > 1 m), interpolados entre 1, 3, 7, 15 y 30 días (no se recalcula el backtest).
#   - bandas desde las emisiones con datos al 14/12/2026 (RANGOS_DESDE): recalibradas por situación al emitir (subida
#     d10 > 0,5 m, bajada < −0,5 m, estable), con las subidas calibradas por una regla fijada de antemano y validación por
#     bloques desde 1990 (experimentos/fase1/; data/processed/rangos_v2.csv, con la cobertura medida en esa validación).
#     La línea central no cambia. Reemitir una fecha anterior da los rangos de entonces.
# Uso: python -m modelo.emitir_v2 [--hasta AAAA-MM-DD] --salida CARPETA
#      escribe corto_proyeccion.json, corto_indicadores.csv, corto_metricas.csv y corto_prueba.csv en CARPETA.
import argparse
import json
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

from modelo.proy_corto_v2 import H, HV, PARAMS, UP, construir, serie_up
from pipeline.rutas import PROC

AQUI = Path(__file__).parent
SEL = 'lgbm_aguas_arriba'
RANGOS_DESDE = pd.Timestamp('2026-12-14')
RANGOS = PROC / 'rangos_v2.csv'


def situacion(d10):
    return 'subida' if d10 > 0.5 else ('bajada' if d10 < -0.5 else 'estable')
MOD = ['persistencia', 'lgbm_asuncion', 'lgbm_aguas_arriba', 'lgbm_aguas_arriba_oni']
NOMBRES_UP = {'66010000': 'Barra do Bugres', '66070004': 'Cáceres', '66120000': 'Porto Conceição', '66600000': 'São Jerônimo',
              '66825000': 'Ladário', '66870000': 'Coxim', '66910000': 'Miranda', '66960008': 'Porto Esperança', '67100000': 'Porto Murtinho'}


def errores_backtest(bt_path=PROC / 'bt_v2.csv'):
    """Métricas, cuantiles de error y cobertura a partir del backtest guardado (fijo: no depende de los datos nuevos)."""
    BT = pd.read_csv(bt_path, parse_dates=['fecha']).rename(columns={'base': 'lgbm_asuncion', 'base+aguas arriba': 'lgbm_aguas_arriba', 'base+aguas arriba+ONI': 'lgbm_aguas_arriba_oni'})
    REG = {'todas las fechas': BT.h > 0, 'crecida o subida': (BT.nivel0 >= 4.5) | (BT.d10 > 0.5), 'bajada': BT.d10 < -0.5, 'subida rápida (>1 m en 10 días)': BT.d10 > 1.0}
    met = []
    for rn, msk in REG.items():
        for h in HV:
            s = BT[msk & (BT.h == h)]
            for k in MOD:
                e = s[k] - s.real
                met.append(dict(regimen=rn, horizonte_dias=h, modelo=k, mae_m=round(e.abs().mean(), 3), rmse_m=round(np.sqrt((e ** 2).mean()), 3), bias_m=round(e.mean(), 3), n=len(s)))
    MET = pd.DataFrame(met)
    REGIME = BT.d10 > 1.0; Q = {}; COV = {}
    for h in HV:
        s = BT[REGIME & (BT.h == h)]; e = s.real - s[SEL]; Q[h] = e.quantile([.05, .2, .8, .95]).values
        cal, tst = e[s.fecha < '2005-01-01'], e[s.fecha >= '2005-01-01']; a, b = cal.quantile([.05, .95]); COV[h] = round(float(((tst >= a) & (tst <= b)).mean()), 2)
    BV = BT[(BT.h.isin([3, 7, 15, 30])) & (BT.fecha >= '2019-01-01')].copy(); BV['fecha_objetivo'] = (BV.fecha + pd.to_timedelta(BV.h, unit='D')).dt.strftime('%Y-%m-%d')
    BV = BV[['fecha_objetivo', 'h', 'real', SEL, 'persistencia']].rename(columns={'h': 'horizonte_dias', 'real': 'nivel_real_m', SEL: 'prediccion_m', 'persistencia': 'quedarse_igual_m'}).round(2)
    return dict(BT=BT, REGIME=REGIME, MET=MET, Q=Q, COV=COV, BV=BV)


def emitir(hasta=None, eb=None):
    """Proyección con los datos hasta `hasta` (None = todo). Devuelve filas para el gráfico, indicadores y estado de las entradas."""
    eb = eb or errores_backtest()
    hasta = pd.Timestamp(hasta) if hasta is not None else None
    D = construir(hasta=hasta)
    XB, XU, fill, obs, Y, ok = D['XB'], D['XU'], D['fill'], D['obs'], D['Y'], D['ok']
    X = pd.concat([XB, XU], axis=1)
    t0 = X.index[-1]; x0 = X.loc[[t0]]; lvl0 = float(fill.iloc[-1])
    # estado de las estaciones aguas arriba en t0: último dato real y si la variable quedó vacía
    entradas = []
    for code, nm in UP.items():
        s = serie_up(code, hasta).dropna()
        ult = s.index.max()
        entradas.append(dict(codigo=code, estacion=NOMBRES_UP[code], ultimo_dato=ult.strftime('%Y-%m-%d'),
                             dias_de_atraso=int((t0 - ult).days), sin_valor=bool(pd.isna(x0[nm].iloc[0]))))
    pred = {}
    for h in H:
        tr = ok & Y[h].notna(); pred[h] = lvl0 + float(lgb.LGBMRegressor(**PARAMS).fit(X[tr], Y.loc[tr, h]).predict(x0)[0])
    Q, COV, MET, BT, REGIME = eb['Q'], eb['COV'], eb['MET'], eb['BT'], eb['REGIME']
    sit = situacion(float(XB.d10.iloc[-1])); nuevos = t0 >= RANGOS_DESDE
    if nuevos:   # rangos recalibrados por situación (13/12/2026)
        RG = pd.read_csv(RANGOS); RG = RG[RG.situacion == sit].set_index('horizonte_dias').loc[HV]
        Q = {h: RG.loc[h, ['e_p05', 'e_p20', 'e_p80', 'e_p95']].values.astype(float) for h in HV}
    qint = lambda h, j: float(np.interp(h, HV, [Q[k][j] for k in HV]))
    rows = []
    for k in range(-90, 1):
        d = t0 + pd.Timedelta(days=k); v = obs.get(d, np.nan)
        rows.append(dict(fecha=d.strftime('%Y-%m-%d'), dia=k, observado=None if pd.isna(v) else round(float(v), 2), prediccion=None, p05=None, p20=None, p80=None, p95=None))
    rows[-1].update(prediccion=round(lvl0, 2), p05=round(lvl0, 2), p20=round(lvl0, 2), p80=round(lvl0, 2), p95=round(lvl0, 2))
    for h in H:
        p = pred[h]
        rows.append(dict(fecha=(t0 + pd.Timedelta(days=h)).strftime('%Y-%m-%d'), dia=h, observado=None, prediccion=round(p, 2),
                         p05=round(p + qint(h, 0), 2), p20=round(p + qint(h, 1), 2), p80=round(p + qint(h, 2), 2), p95=round(p + qint(h, 3), 2)))
    IND = []
    for h in [3, 7, 15, 30]:
        s = BT[REGIME & (BT.h == h)]; e = (s.real - s[SEL]).values; p = pred[h]; dl = p - lvl0
        m = MET[(MET.regimen == 'subida rápida (>1 m en 10 días)') & (MET.horizonte_dias == h)].set_index('modelo')
        extra = dict(situacion=sit, cobertura_amplio_pct=int(RG.loc[h, 'cobertura_amplio_pct']), cobertura_central_pct=int(RG.loc[h, 'cobertura_central_pct'])) if nuevos else {}
        IND.append(dict(horizonte_dias=h, fecha_final=(t0 + pd.Timedelta(days=h)).strftime('%Y-%m-%d'), ultimo_nivel_m=round(lvl0, 2), nivel_proyectado_m=round(p, 2), diferencia_m=round(dl, 2),
                        tendencia='creciente' if dl > 0.10 else ('descendente' if dl < -0.10 else 'estable'), rango_amplio_min_m=round(p + Q[h][0], 2), rango_amplio_max_m=round(p + Q[h][3], 2),
                        cobertura_rango_amplio_prueba=round(RG.loc[h, 'cobertura_amplio_pct'] / 100, 2) if nuevos else COV[h], **extra, error_medio_m=float(m.loc[SEL, 'mae_m']), error_persistencia_m=float(m.loc['persistencia', 'mae_m']), error_modelo_anterior_m=float(m.loc['lgbm_asuncion', 'mae_m']),
                        prob_sobre_5_5_pct=round(100 * float(np.mean(p + e > 5.5))), n_errores=len(e)))
    return dict(t0=t0, nivel0=lvl0, rows=rows, IND=pd.DataFrame(IND), entradas=entradas, pred=pred)


def meta_v2(t0, entradas):
    code = (AQUI / 'proy_corto_v2.py').read_text()
    ult_ana = max(e['ultimo_dato'] for e in entradas)
    return [{"label": "Modelo", "value": "LightGBM directo, un modelo por horizonte (1–30 días), que predice el cambio de nivel en Asunción. Versión 2: además del nivel de Asunción usa 9 estaciones de aguas arriba (ANA, Brasil). Elegido frente a persistencia, la versión solo-Asunción y una versión con índice El Niño (ONI), por menor error fuera de muestra."},
            {"label": "Variables", "value": "Asunción: nivel, cambios a 1–90 días, desvíos de medias de 7/30/90 días, variabilidad, aceleración, época del año. Aguas arriba (Barra do Bugres, Cáceres, Porto Conceição, São Jerônimo, Ladário, Coxim, Miranda, Porto Esperança, Porto Murtinho): nivel y cambios a 7, 15, 30 y 60 días."},
            {"label": "Incertidumbre", "value": ("Rangos recalibrados el 13/12/2026: errores fuera de muestra del modelo en la misma situación al emitir (subida, bajada o estable), con las subidas calibradas por una regla fijada de antemano y validación por bloques desde 1990 (experimentos/fase1/ en el repositorio), interpolados entre 1, 3, 7, 15 y 30 días. La línea central no cambió." if t0 >= RANGOS_DESDE else "Percentiles 5–95 y 20–80 de los errores fuera de muestra en fechas con subida de más de 1 m en 10 días, interpolados entre 1, 3, 7, 15 y 30 días.")},
            {"label": "Entrada", "value": f"nivel_rio_asuncion_1904_2026.csv (DMH, hasta {t0.strftime('%d/%m/%Y')}); estaciones ANA hasta {pd.Timestamp(ult_ana).strftime('%d/%m/%Y')}"},
            {"label": "proy_corto_v2.py", "value": code, "type": "code", "lang": "python"}]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--hasta', default=None)
    ap.add_argument('--salida', required=True)
    a = ap.parse_args()
    out = Path(a.salida); out.mkdir(parents=True, exist_ok=True)
    eb = errores_backtest()
    r = emitir(a.hasta, eb)
    json.dump({"rows": r['rows'], "meta": meta_v2(r['t0'], r['entradas'])}, open(out / 'corto_proyeccion.json', 'w'), ensure_ascii=False)
    r['IND'].to_csv(out / 'corto_indicadores.csv', index=False); eb['MET'].to_csv(out / 'corto_metricas.csv', index=False); eb['BV'].to_csv(out / 'corto_prueba.csv', index=False)
    print('emitida con datos hasta', r['t0'].date(), {h: round(r['pred'][h], 2) for h in (1, 3, 7, 15, 30)})
    for e in r['entradas']:
        if e['dias_de_atraso'] > 0: print(f"  aviso: {e['estacion']} con {e['dias_de_atraso']} días de atraso (último dato {e['ultimo_dato']})")


if __name__ == '__main__':
    main()
