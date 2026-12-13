# candidato.py — modelo CANDIDATO en paralelo (decidido el 13/12/2026). NO se muestra en la página.
#   - Variables: las del v2, con cada estación ANA atrasada como llega (1 día; Porto Murtinho, 2): línea base honesta.
#   - Línea central: mediana (LightGBM con objetivo de cuantil 0,5), un modelo por horizonte 1–30 días.
#   - Rangos 5–95 y 20–80: errores del backtest de la Fase 1 por situación al emitir (subida d10 > 0,5 m, bajada < −0,5 m,
#     estable), con las subidas calibradas por una regla fijada antes (experimentos/fase1/calibrar_subidas.py);
#     data/processed/candidato_rangos.csv, interpolados entre 1, 3, 7, 15 y 30 días.
# Guarda una proyección por fecha de dato de Asunción en data/forecasts_candidato/AAAA-MM-DD.json; nunca sobrescribe.
# Solo reemplaza al v2 si mejora en la validación por bloques Y en el seguimiento de esta crecida (regla del usuario).
# Uso: python -m modelo.candidato
import json
from datetime import datetime, timezone

import lightgbm as lgb
import numpy as np
import pandas as pd

from modelo.proy_corto_v2 import H, HV, PARAMS, UP, construir
from modelo.registrar import asuncion, entorno
from pipeline.entradas import huella
from pipeline.rutas import ASU, PROC, ROOT, estacion

DEST = ROOT / 'data' / 'forecasts_candidato'
RANGOS = PROC / 'candidato_rangos.csv'
ATRASO = {nm: 1 for nm in UP.values()}; ATRASO['pmurtinho'] = 2


def atrasar(XU):
    out = XU.copy()
    for nm, l in ATRASO.items():
        cols = [c for c in XU.columns if c == nm or c.startswith(nm + '_')]
        out[cols] = XU[cols].shift(l)
    return out


def emitir(hasta=None):
    D = construir(hasta=pd.Timestamp(hasta) if hasta is not None else None)
    X = pd.concat([D['XB'], atrasar(D['XU'])], axis=1); Y, ok, fill = D['Y'], D['ok'], D['fill']
    t0 = X.index[-1]; x0 = X.loc[[t0]]; n0 = float(fill.iloc[-1]); d10 = float(D['XB'].d10.iloc[-1])
    sit = 'subida' if d10 > 0.5 else ('bajada' if d10 < -0.5 else 'estable')
    R = pd.read_csv(RANGOS); R = R[R.situacion == sit].set_index('horizonte_dias').loc[HV]
    filas = []
    for h in H:
        tr = ok & Y[h].notna()
        m = lgb.LGBMRegressor(**PARAMS, objective='quantile', alpha=0.5).fit(X[tr], Y.loc[tr, h])
        p = n0 + float(m.predict(x0)[0]); q = {k: float(np.interp(h, HV, R[f'e_{k}'].values)) for k in ('p05', 'p20', 'p80', 'p95')}
        filas.append(dict(fecha=(t0 + pd.Timedelta(days=h)).strftime('%Y-%m-%d'), dia=h, prediccion=round(p, 2), **{k: round(p + v, 2) for k, v in q.items()}))
    return dict(t0=t0, nivel0=n0, d10=d10, situacion=sit, filas=filas)


def main():
    D = asuncion().index.max(); f = DEST / f'{D:%Y-%m-%d}.json'
    if f.exists(): print(f'candidato: ya existe la proyección con datos al {D.date()}, no se toca'); return None
    r = emitir()
    assert r['t0'] == D, f"el candidato tomó {r['t0'].date()} y Asunción termina el {D.date()}"
    codigo = [ROOT / 'scripts' / 'modelo' / n for n in ('candidato.py', 'proy_corto_v2.py')]
    doc = dict(modelo='candidato (q50 + rangos por situación, subidas calibradas; ANA atrasada como llega)', experimental=True, publicado=False,
               datos_hasta=f'{D:%Y-%m-%d}', nivel_al_emitir_m=round(r['nivel0'], 2), subida_10d_m=round(r['d10'], 2), situacion=r['situacion'],
               emitida_utc=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), entorno=entorno(),
               archivos_entrada=huella([ASU] + [estacion(c) for c in UP] + [RANGOS] + codigo), proyeccion=r['filas'])
    DEST.mkdir(parents=True, exist_ok=True)
    with open(f, 'x') as fh: json.dump(doc, fh, ensure_ascii=False, indent=1)
    print(f"candidato: datos al {D.date()} ({r['situacion']}) guardado en {f.relative_to(ROOT)}; "
          + ', '.join(f"{x['dia']} d: {x['prediccion']:.2f} m [{x['p05']:.2f}–{x['p95']:.2f}]" for x in r['filas'] if x['dia'] in (3, 7, 15, 30)))
    return f


if __name__ == '__main__':
    main()
