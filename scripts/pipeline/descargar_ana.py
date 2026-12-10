# descargar_ana.py — niveles recientes de 9 estaciones de la ANA (Brasil) por telemetría:
# ServiceANA.asmx/DadosHidrometeorologicos, lecturas cada 15 min -> promedio diario simple (mismo método que los CSV actuales).
#
# Reglas:
#   - Solo se guardan días COMPLETOS (anteriores a hoy, hora de Brasil): el promedio de un día a medias, con los picos que tienen
#     algunos sensores, no es comparable con el de un día entero.
#   - Se piden los últimos REVISAR días que ya tenemos y se reemplazan (la telemetría se completa o corrige con atraso).
#   - Un día sin lecturas válidas queda faltante.
#   - 'fuente' = la que ya usa cada archivo para la telemetría ('ANA telemetria'; en Ladário, 'ANA').
# Uso: python -m pipeline.descargar_ana
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

from pipeline.rutas import estacion

URL = 'https://telemetriaws1.ana.gov.br/ServiceANA.asmx/DadosHidrometeorologicos'
REVISAR = 7
MAX_DIAS = 60            # tope de una sola descarga si falta mucho (el servicio es lento)
ESTACIONES = {'66010000': 'Barra do Bugres', '66070004': 'Cáceres', '66120000': 'Porto Conceição', '66600000': 'São Jerônimo',
              '66825000': 'Ladário', '66870000': 'Coxim', '66910000': 'Miranda', '66960008': 'Porto Esperança', '67100000': 'Porto Murtinho'}


def pedir(code, ini, fin):
    params = dict(codEstacao=code, dataInicio=ini.strftime('%d/%m/%Y'), dataFim=fin.strftime('%d/%m/%Y'))
    for intento in range(3):
        try:
            r = requests.get(URL, params=params, timeout=180)
            r.raise_for_status()
            return r.content
        except requests.RequestException:
            if intento == 2: raise
            time.sleep(10 * (intento + 1))


def promedios(xml):
    """{fecha: (nivel medio cm, n lecturas)} por día local de la estación."""
    root = ET.fromstring(xml)
    rows = [(e.findtext('DataHora'), e.findtext('Nivel')) for e in root.iter('DadosHidrometereologicos')]
    if not rows: return {}
    d = pd.DataFrame(rows, columns=['dh', 'nivel'])
    d['dh'] = pd.to_datetime(d.dh.str.strip(), errors='coerce'); d['nivel'] = pd.to_numeric(d.nivel, errors='coerce')
    d = d.dropna()
    g = d.groupby(d.dh.dt.normalize()).nivel.agg(['mean', 'count'])
    return {t: (round(float(r['mean']), 1), int(r['count'])) for t, r in g.iterrows()}


def actualizar_estacion(code, hoy):
    f = estacion(code)
    d = pd.read_csv(f, parse_dates=['fecha']).drop_duplicates('fecha', keep='last').set_index('fecha').sort_index()
    fuente = d.fuente.iloc[-1] if d.fuente.iloc[-1].startswith('ANA') and d.fuente.iloc[-1] != 'ANA serie historica' else 'ANA telemetria'
    ultimo = d.nivel_cm.dropna().index.max()
    ini = max(ultimo - pd.Timedelta(days=REVISAR), hoy - pd.Timedelta(days=MAX_DIAS))
    fin = hoy - pd.Timedelta(days=1)
    if ini > fin: return dict(agregados=[], corregidos=[], ultimo=ultimo)
    prom = promedios(pedir(code, ini, hoy))
    agregados, corregidos = [], []
    for t, (v, n) in sorted(prom.items()):
        if t < ini or t > fin: continue  # fuera de la ventana o día de hoy (incompleto)
        if t in d.index and pd.notna(d.at[t, 'nivel_cm']):
            antes = float(d.at[t, 'nivel_cm'])
            if abs(antes - v) > 0.05:
                if d.at[t, 'fuente'] == 'ANA serie historica': continue  # el dato consistido manda
                corregidos.append((t.date(), antes, v)); d.at[t, 'nivel_cm'] = v; d.at[t, 'fuente'] = fuente
        else:
            agregados.append(t.date()); d.loc[t, ['nivel_cm', 'fuente']] = [v, fuente]
    if agregados or corregidos:
        d = d.sort_index(); d.index = d.index.strftime('%Y-%m-%d'); d.index.name = 'fecha'
        d.reset_index().to_csv(f, index=False)
    return dict(agregados=agregados, corregidos=corregidos, ultimo=max([ultimo] + [pd.Timestamp(a) for a in agregados]))


def main():
    hoy = pd.Timestamp.now(tz='America/Sao_Paulo').tz_localize(None).normalize()
    cambios, fallas = {}, []

    def uno(code):
        try: return code, actualizar_estacion(code, hoy), None
        except Exception as e: return code, None, e  # noqa: BLE001

    with ThreadPoolExecutor(max_workers=3) as ex:
        for code, r, err in ex.map(uno, ESTACIONES):
            nombre = ESTACIONES[code]
            if err is not None:
                fallas.append(nombre); print(f'ana {nombre:16s} ERROR {type(err).__name__}: {err}', file=sys.stderr); continue
            msg = f'ana {nombre:16s} último día completo {r["ultimo"].date()}'
            if r['agregados']: msg += f' | agregados {", ".join(map(str, r["agregados"]))}'
            if r['corregidos']: msg += ' | corregidos ' + ', '.join(f'{t}: {a}→{b}' for t, a, b in r['corregidos'])
            print(msg)
            if r['agregados'] or r['corregidos']: cambios[nombre] = r
    return dict(cambios=cambios, fallas=fallas)


if __name__ == '__main__':
    r = main()
    sys.exit(1 if len(r['fallas']) == len(ESTACIONES) else 0)
