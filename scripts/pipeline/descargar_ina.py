# descargar_ina.py — alturas de la Prefectura Naval Argentina publicadas por el INA (Sistema de Alerta, alerta.ina.gob.ar,
# API pública "a5"). Cita: "INA – Sistema de Alerta (escala de Prefectura Naval Argentina)".
#
# - La primera vez baja la historia de cada serie (Corrientes desde 1901, el resto desde 2015) y después solo los días nuevos:
#   UNA consulta por día para todas las series juntas, en la primera corrida desde las 14:00 de Paraguay (el INA carga el
#   dato del día hacia las 11:40, a veces hasta las 16:40 o al día siguiente).
# - Revisa los últimos REVISAR días: si el INA corrigió un valor, se reemplaza (fuente oficial) y queda en cambios.csv.
# - Un día sin dato queda faltante: no se rellena. Quien use la serie toma el último día disponible (y lo dice).
# - No bloquea la cadena: si el INA no responde, imprime 'ina: AVISO ...' y sigue con lo que había.
# Fecha: la del timestamp en UTC (en los años recientes el dato del día viene a las 03:00 UTC = 00:00 de Argentina; en
# otros períodos a otras horas del mismo día UTC). La hora real de lectura no viene en los datos.
# Archivos: data/raw/ina/<serie>_<nombre>.csv (fecha, nivel_m, lecturas, fecha_carga, fecha_descarga), cambios.csv, descargas.csv.
# Uso: python -m pipeline.descargar_ina [--forzar]
import argparse
import json
import sys
import time
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests

from pipeline.rutas import RAW

URL = 'https://alerta.ina.gob.ar/a5/obs/puntual/observaciones'
DIR = RAW / 'ina'
UA = {'User-Agent': 'crecidas-rio-paraguay (analisis no oficial; github.com/alanhlopez/crecidas-rio-paraguay)'}
PY = timezone(timedelta(hours=-3))
HORA_MIN, REVISAR, TIMEOUT = 14, 7, 90
# serie: (archivo, estación, río, desde). Todas son escalas de la Prefectura (propietario PNA en el INA).
SERIES = {
    19: ('19_Corrientes', 'Corrientes', 'Paraná', '1901-01-01'),
    17: ('17_Itati', 'Itatí', 'Paraná', '2015-01-01'),
    18: ('18_Paso_de_la_Patria', 'Paso de la Patria', 'Paraná', '2015-01-01'),
    16: ('16_Ita_Ibate', 'Itá Ibaté', 'Paraná', '2015-01-01'),
    15: ('15_Ituzaingo', 'Ituzaingó', 'Paraná', '2015-01-01'),
    14: ('14_Posadas', 'Posadas', 'Paraná', '2015-01-01'),
    9: ('9_Puerto_Iguazu', 'Puerto Iguazú', 'Iguazú', '2015-01-01'),
    57: ('57_Puerto_Formosa', 'Puerto Formosa', 'Paraguay', '2015-01-01'),
    55: ('55_Puerto_Pilcomayo', 'Puerto Pilcomayo', 'Paraguay', '2015-01-01'),
    58: ('58_Puerto_Bermejo', 'Puerto Bermejo (río Paraguay; no es el río Bermejo)', 'Paraguay', '2015-01-01'),
}


def archivo(s):
    return DIR / f'{SERIES[s][0]}.csv'


def diario(obs, hoy):
    """Lecturas crudas -> una fila por serie y fecha (UTC): promedio si hay más de una lectura."""
    o = pd.DataFrame(obs)
    if o.empty:
        return o
    o['fecha'] = pd.to_datetime(o.timestart, utc=True).dt.strftime('%Y-%m-%d')
    o['carga'] = pd.to_datetime(o.timeupdate, utc=True).dt.tz_convert(PY).dt.strftime('%Y-%m-%d %H:%M')
    g = o.groupby(['series_id', 'fecha']).agg(nivel_m=('valor', 'mean'), lecturas=('valor', 'size'), fecha_carga=('carga', 'max')).reset_index()
    g['nivel_m'] = g.nivel_m.round(3); g['fecha_descarga'] = hoy
    return g


def guardar(g, hoy):
    nuevas, cambios = 0, []
    for s, d in g.groupby('series_id'):
        s = int(s)
        if s not in SERIES: continue
        d = d.drop(columns='series_id').set_index('fecha')
        f = archivo(s)
        viejo = pd.read_csv(f, dtype={'fecha': str}).set_index('fecha') if f.exists() else d.iloc[:0]
        lim = (pd.Timestamp(hoy) - pd.Timedelta(days=REVISAR)).strftime('%Y-%m-%d')
        comun = d.index.intersection(viejo.index)
        for k in comun:
            if abs(viejo.at[k, 'nivel_m'] - d.at[k, 'nivel_m']) > 0.0005:
                if k >= lim:
                    cambios.append(dict(serie=s, fecha=k, guardado=viejo.at[k, 'nivel_m'], nuevo=d.at[k, 'nivel_m'], fecha_descarga=hoy))
                    viejo.loc[k] = d.loc[k]
        agregar = d.loc[d.index.difference(viejo.index)]
        nuevas += len(agregar)
        if len(agregar) or cambios:
            pd.concat([viejo, agregar]).sort_index().to_csv(f)
    if cambios:
        fc = DIR / 'cambios.csv'
        pd.DataFrame(cambios).to_csv(fc, mode='a', header=not fc.exists(), index=False)
    return nuevas, cambios


def pedir(series, desde, hasta):
    r = requests.get(URL, params=dict(series_id=','.join(map(str, series)), timestart=desde, timeend=hasta), headers=UA, timeout=TIMEOUT)
    r.raise_for_status()
    return r.json()


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('--forzar', action='store_true')
    a = ap.parse_args(argv or [])
    ahora = datetime.now(PY); hoy = ahora.strftime('%Y-%m-%d'); manana = (ahora + timedelta(days=1)).strftime('%Y-%m-%d')
    DIR.mkdir(parents=True, exist_ok=True)
    flog = DIR / 'descargas.csv'
    log = pd.read_csv(flog, dtype=str) if flog.exists() else pd.DataFrame(columns=['fecha_descarga', 'pedido', 'resultado'])
    if not a.forzar and ahora.hour < HORA_MIN:
        print(f'ina: todavía no ({ahora:%H:%M}; se baja desde las {HORA_MIN}:00)'); return {'fallas': []}
    if not a.forzar and (log.fecha_descarga == hoy).any():
        print('ina: ya se bajó hoy'); return {'fallas': []}
    # agrupar pedidos: series sin archivo -> desde su inicio; las demás -> desde (último día común − REVISAR)
    pedidos = {}
    for s, (_, _, _, desde) in SERIES.items():
        f = archivo(s)
        if f.exists():
            ult = pd.read_csv(f, usecols=['fecha']).fecha.max()
            desde = (pd.Timestamp(ult) - pd.Timedelta(days=REVISAR)).strftime('%Y-%m-%d')
        pedidos.setdefault('historia' if not f.exists() else 'nuevos', []).append((s, desde))
    t0, fallas, total, todos_cambios, nuevo_log = time.time(), [], 0, [], []
    for tipo, lista in pedidos.items():
        grupos = {}
        for s, desde in lista: grupos.setdefault(desde if tipo == 'historia' else min(d for _, d in lista), []).append(s)
        for desde, ss in grupos.items():
            try:
                obs = pedir(ss, desde, manana)
                n, c = guardar(diario(obs, hoy), hoy); total += n; todos_cambios += c
                nuevo_log.append(dict(fecha_descarga=hoy, pedido=f'{tipo} {desde} series {",".join(map(str, ss))}', resultado=f'{len(obs)} lecturas'))
            except Exception as e:
                fallas += [SERIES[s][1] for s in ss]
                nuevo_log.append(dict(fecha_descarga=hoy, pedido=f'{tipo} {desde} series {",".join(map(str, ss))}', resultado=f'error: {type(e).__name__}'))
                print(f'ina: AVISO no respondió ({type(e).__name__}: {e}); la cadena sigue con lo que había')
    if nuevo_log:
        pd.concat([log, pd.DataFrame(nuevo_log)]).to_csv(flog, index=False)
    atrasadas = []
    for s in SERIES:
        if archivo(s).exists():
            u = pd.read_csv(archivo(s), usecols=['fecha']).fecha.max()
            if u < hoy: atrasadas.append(f'{SERIES[s][1].split(" (")[0]} al {u[8:]}/{u[5:7]}')
    print(f'ina: {total} días nuevos, {len(todos_cambios)} corregidos por el INA ({time.time() - t0:.0f} s)'
          + (f'; sin dato de hoy: {", ".join(atrasadas)}' if atrasadas else ''))
    for c in todos_cambios[:20]:
        print(f"ina: AVISO corrigió serie {c['serie']} {c['fecha']}: {c['guardado']} -> {c['nuevo']}")
    return {'fallas': fallas}


if __name__ == '__main__':
    main(sys.argv[1:])
