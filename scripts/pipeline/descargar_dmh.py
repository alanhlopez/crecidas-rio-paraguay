# descargar_dmh.py — descarga incremental de niveles de la DMH (meteorologia.gov.py, páginas "ver más", 15 filas por página,
# la más reciente primero).
#
# Reglas:
#   - Lee páginas hasta cubrir la ventana de revisión (los últimos REVISAR días que ya tenemos) o hasta MAX_PAGINAS.
#   - Dentro de la ventana, lo que publica la DMH reemplaza lo que había (la DMH corrige días anteriores). Antes de la
#     ventana solo se agregan fechas que faltan: nunca se reescribe la historia vieja.
#   - Un día que la DMH no publicó queda faltante (no se interpola ni se copia el anterior).
#   - Si una estación no responde, se sigue con las demás y se informa; la cadena trabaja con lo que haya.
# Uso: python -m pipeline.descargar_dmh
import re
import sys
import time

import pandas as pd
import requests

from pipeline.rutas import ASU, EST, PAR

URL = 'https://www.meteorologia.gov.py/nivel-rio/vermas_convencional.php?code={code}&page={page}'
REVISAR = 7
MAX_PAGINAS = 40          # 600 días: tope de seguridad si falta mucho
PAUSA = 1.0               # segundos entre pedidos
HEADERS = {'User-Agent': 'Mozilla/5.0 (compatible; crecidas-rio-paraguay/1.0; datos publicos)'}
FILA = re.compile(r'<span>(\d{2}-\d{2}-\d{4})</span></td><td[^>]*><span>\s*([^<]*?)\s*</span>')
NUM = re.compile(r'^(-?\d+(?:[.,]\d+)?)\s*m$')

# código DMH -> (nombre, archivo, unidad)   unidad 'm' = columna nivel_m (Asunción), 'cm' = nivel_cm + fuente 'DMH'
ESTACIONES = {
    '2000086218': ('Asunción', ASU, 'm'),
    '2000086033': ('Bahía Negra', EST / '67005000_Bahia_Negra.csv', 'cm'),
    '2000086010': ('Fuerte Olimpo', EST / '67024000_Fuerte_Olimpo.csv', 'cm'),
    '2000086088': ('Vallemí', EST / '67120000_Puerto_Vallemi.csv', 'cm'),
    '2000086134': ('Concepción', EST / '67400000_Concepcion.csv', 'cm'),
    '2000086255': ('Pilar', EST / '67900000_Pilar.csv', 'cm'),
    '2000086254': ('Alberdi', PAR / 'DMH_Alberdi.csv', 'cm'),
    '2000086252': ('Humaitá', PAR / 'DMH_Humaita.csv', 'cm'),
    '2000086261': ('Ayolas', PAR / 'DMH_Ayolas.csv', 'cm'),
    '2000086288': ('Itá Corá', PAR / 'DMH_Ita_Cora.csv', 'cm'),
    '2000086258': ('Paso de Patria', PAR / 'DMH_Paso_de_Patria.csv', 'cm'),
}


def leer_pagina(sesion, code, page):
    """Devuelve [(fecha, nivel_m | None, texto)] de una página. nivel None = celda no numérica (se informa, no se guarda)."""
    for intento in range(3):
        try:
            r = sesion.get(URL.format(code=code, page=page), headers=HEADERS, timeout=30)
            r.raise_for_status()
            break
        except requests.RequestException as e:
            if intento == 2: raise
            time.sleep(5 * (intento + 1))
    filas = []
    for f, txt in FILA.findall(r.text):
        m = NUM.match(txt)
        filas.append((pd.Timestamp(f'{f[6:]}-{f[3:5]}-{f[:2]}'), float(m.group(1).replace(',', '.')) if m else None, txt))
    return filas


def descargar(sesion, code, desde):
    """Lee páginas hasta llegar a una fecha <= desde. Devuelve {fecha: nivel_m} (si una fecha aparece dos veces, vale la primera)."""
    datos, raros = {}, []
    for page in range(1, MAX_PAGINAS + 1):
        filas = leer_pagina(sesion, code, page)
        if not filas: break
        for t, v, txt in filas:
            if v is None: raros.append(f'{t.date()} "{txt}"'); continue
            datos.setdefault(t, v)
        if min(t for t, _, _ in filas) <= desde: break
        time.sleep(PAUSA)
    return datos, raros


def fusionar(archivo, unidad, nuevos, hoy):
    """Mezcla lo descargado con el CSV. Devuelve (agregados, corregidos[(fecha, antes, ahora)])."""
    d = pd.read_csv(archivo, parse_dates=['fecha'])
    col = 'nivel_m' if unidad == 'm' else 'nivel_cm'
    es_int = pd.api.types.is_integer_dtype(d[col])
    d = d.drop_duplicates('fecha', keep='last').set_index('fecha').sort_index()
    ultimo = d[col].dropna().index.max()
    ventana = ultimo - pd.Timedelta(days=REVISAR)
    agregados, corregidos = [], []
    for t, v_m in sorted(nuevos.items()):
        if t > hoy: continue  # fecha futura: error de la fuente, se ignora
        v = round(v_m, 2) if unidad == 'm' else int(round(v_m * 100))
        if t in d.index and pd.notna(d.at[t, col]):
            antes = d.at[t, col]
            if t >= ventana and abs(float(antes) - v) > 1e-9:
                corregidos.append((t.date(), antes, v)); d.at[t, col] = v
                if 'fuente' in d: d.at[t, 'fuente'] = 'DMH'
        else:
            agregados.append(t.date()); d.loc[t, col] = v
            if 'fuente' in d: d.at[t, 'fuente'] = 'DMH'
    if agregados or corregidos:
        d = d.sort_index()
        if es_int: d[col] = d[col].round().astype('Int64')
        d.index = d.index.strftime('%Y-%m-%d'); d.index.name = 'fecha'
        d.reset_index().to_csv(archivo, index=False)
    return agregados, corregidos


def main():
    hoy = pd.Timestamp.now(tz='America/Asuncion').tz_localize(None).normalize()
    sesion = requests.Session()
    cambios, fallas = {}, []
    for code, (nombre, archivo, unidad) in ESTACIONES.items():
        try:
            d = pd.read_csv(archivo, parse_dates=['fecha'])
            ultimo = d['nivel_m' if unidad == 'm' else 'nivel_cm'].dropna().pipe(lambda s: d.loc[s.index, 'fecha']).max()
            datos, raros = descargar(sesion, code, ultimo - pd.Timedelta(days=REVISAR))
            ag, co = fusionar(archivo, unidad, datos, hoy)
            ult = max(datos) if datos else None
            msg = f'dmh {nombre:15s} último publicado {ult.date() if ult else "—"}'
            if ag: msg += f' | agregados {", ".join(map(str, ag))}'
            if co: msg += ' | corregidos ' + ', '.join(f'{t}: {a}→{b}' for t, a, b in co)
            if raros: msg += f' | celdas no numéricas: {"; ".join(raros[:3])}'
            print(msg)
            if ag or co: cambios[nombre] = dict(agregados=ag, corregidos=co)
        except Exception as e:  # noqa: BLE001 — una estación caída no frena a las demás
            fallas.append(nombre); print(f'dmh {nombre:15s} ERROR {type(e).__name__}: {e}', file=sys.stderr)
        time.sleep(PAUSA)
    return dict(cambios=cambios, fallas=fallas)


if __name__ == '__main__':
    r = main()
    sys.exit(1 if len(r['fallas']) == len(ESTACIONES) else 0)
