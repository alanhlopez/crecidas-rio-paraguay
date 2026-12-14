# descargar_dmh_pronosticos.py — pronósticos de nivel publicados por la DMH (uso INTERNO: no va a la web ni al modelo).
#   - "Pronóstico Hidrológico, DD de mes de AAAA" (Boletin_hidrologico_*.pdf): semanal, niveles a +7 y +14 días con ±20 cm.
#   - "Informe de monitoreo y perspectivas hidrológicas" (Informe_Hidrologico_Crecidas_*.pdf): ocasional, +7 días con rango.
# Una vez por día revisa https://www.meteorologia.gov.py/publicaciones/ y baja solo los PDF nuevos (un pedido por PDF).
#   data/raw/dmh_pronosticos/pdf/          los PDF tal como se publicaron (nunca se reemplazan)
#   data/raw/dmh_pronosticos/pronosticos.csv  una fila por (documento, estación, fecha objetivo), extraída con pdftotext;
#                                          'revisado' queda vacío hasta revisarlo a mano (el formato del PDF puede cambiar).
# Uso: python -m pipeline.descargar_dmh_pronosticos [--forzar]
import re
import subprocess
import sys
import time
from datetime import date, datetime, timezone

import pandas as pd
import requests

from pipeline.rutas import ROOT

PUB = 'https://www.meteorologia.gov.py/publicaciones/'
HEADERS = {'User-Agent': 'Mozilla/5.0 (compatible; crecidas-rio-paraguay/1.0; datos publicos)'}
DIR = ROOT / 'data' / 'raw' / 'dmh_pronosticos'; PDF = DIR / 'pdf'; CSV = DIR / 'pronosticos.csv'; MARCA = DIR / 'ultima_revision.txt'
PATRON = re.compile(r'https://www\.meteorologia\.gov\.py/wp-content/uploads/\d{4}/\d{2}/((?:Boletin_hidrologico|Informe_Hidrologico_Crecidas)[^"\'<>\s]*\.pdf)', re.I)
MESES = {'ene': 1, 'feb': 2, 'mar': 3, 'abr': 4, 'may': 5, 'jun': 6, 'jul': 7, 'ago': 8, 'sep': 9, 'set': 9, 'oct': 10, 'nov': 11, 'dic': 12}
COLS = ['documento', 'tipo', 'emitido', 'datos_al', 'estacion', 'nivel_al_emitir_m', 'fecha_objetivo', 'nivel_pronosticado_m',
        'rango_min_m', 'rango_max_m', 'descargado_utc', 'revisado']
num = lambda s: float(s.replace(',', '.'))


def texto(pdf):
    return subprocess.run(['pdftotext', '-layout', str(pdf), '-'], capture_output=True, text=True, check=True).stdout


def leer_boletin(t, doc):
    """Tabla 'Pronóstico semanal de alturas hidrométricas': Estación / Fecha | actual (fecha) | +7 | +14."""
    em = re.search(r'Fecha de elaboraci[oó]n:\s*(\d{2})-(\d{2})-(\d{4})', t)
    emit = date(int(em.group(3)), int(em.group(2)), int(em.group(1)))
    cab = re.search(r'Estaci[oó]n / Fecha\s+(\d{1,2}) (\w{3})\s+(\d{1,2}) (\w{3})\s+(\d{1,2}) (\w{3})', t)
    fechas = []
    for d, m in zip(cab.groups()[0::2], cab.groups()[1::2]):
        mm = MESES[m.lower()]; y = emit.year + (1 if mm < emit.month else 0); fechas.append(date(y, mm, int(d)))
    inc = re.search(r'Incertidumbre:\s*\+/-\s*(\d+)\s*cm', t); u = int(inc.group(1)) / 100 if inc else None
    filas = []
    for m in re.finditer(r'^\s*([A-ZÁÉÍÓÚ][\wÁÉÍÓÚáéíóúñ ]+?)\s+(-?\d+,\d+)\s+[+-]?\d+\s+(-?\d+,\d+)\s+(-?\d+,\d+)\s*$', t, re.M):
        est, act, p1, p2 = m.group(1).strip(), num(m.group(2)), num(m.group(3)), num(m.group(4))
        for f, p in [(fechas[1], p1), (fechas[2], p2)]:
            filas.append(dict(documento=doc, tipo='boletín semanal', emitido=emit, datos_al=fechas[0], estacion=est, nivel_al_emitir_m=act,
                              fecha_objetivo=f, nivel_pronosticado_m=p, rango_min_m=None if u is None else round(p - u, 2), rango_max_m=None if u is None else round(p + u, 2)))
    return filas


def leer_informe(t, doc):
    """Tablas por subcuenca: Estación | nivel (dd/mm/aaaa) | umbrales | categoría | pronóstico +7d (dd/mm/aaaa) [mín–máx]."""
    dat = re.search(r'Nivel Actual\s+Umbrales.*?\n.*?\((\d{2})/(\d{2})/(\d{4})\).*?\((\d{2})/(\d{2})/(\d{4})\)', t, re.S)
    if not dat: return []
    d0 = date(int(dat.group(3)), int(dat.group(2)), int(dat.group(1))); d1 = date(int(dat.group(6)), int(dat.group(5)), int(dat.group(4)))
    lin = t.splitlines(); filas = []
    for i, l in enumerate(lin):
        m = re.match(r'^\s*([A-ZÁÉÍÓÚ][\wÁÉÍÓÚáéíóú ]+?)\s+(\d+\.\d+) m\s+[\d. /]+\s+\S+.*?([+-]\d+\.\d+) m', l)
        if not m: continue
        ant = next((re.search(r'(\d+\.\d+) m', x) for x in reversed(lin[max(0, i - 3):i]) if re.search(r'^\s+(\d+\.\d+) m\s', x)), None)
        des = next((re.search(r'\[(\d+\.\d+)[–-](\d+\.\d+)\]', x) for x in lin[i + 1:i + 4] if re.search(r'\[\d', x)), None)
        if not ant: continue
        filas.append(dict(documento=doc, tipo='informe de crecidas', emitido=None, datos_al=d0, estacion=m.group(1).strip(), nivel_al_emitir_m=float(m.group(2)),
                          fecha_objetivo=d1, nivel_pronosticado_m=float(ant.group(1)), rango_min_m=float(des.group(1)) if des else None, rango_max_m=float(des.group(2)) if des else None))
    return filas


def procesar(pdf):
    t = texto(pdf); doc = pdf.name
    return leer_boletin(t, doc) if doc.lower().startswith('boletin') else leer_informe(t, doc)


def main(forzar=False):
    DIR.mkdir(parents=True, exist_ok=True); PDF.mkdir(exist_ok=True)
    hoy = date.today().isoformat()
    if not forzar and MARCA.exists() and MARCA.read_text().strip() == hoy:
        print('dmh_pronosticos: ya se revisó hoy'); return
    r = requests.get(PUB, headers=HEADERS, timeout=90); r.raise_for_status()
    urls = {m.group(1): m.group(0) for m in PATRON.finditer(r.text)}
    A = pd.read_csv(CSV, dtype=str) if CSV.exists() else pd.DataFrame(columns=COLS)
    nuevos = []
    for nombre, url in sorted(urls.items()):
        f = PDF / nombre
        if not f.exists():
            time.sleep(3); g = requests.get(url, headers=HEADERS, timeout=180); g.raise_for_status(); f.write_bytes(g.content)
        if nombre in set(A.documento): continue
        filas = procesar(f)
        if not filas: print(f'dmh_pronosticos: AVISO no se pudo leer la tabla de {nombre} (¿cambió el formato?)'); continue
        ahora = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        nuevos += [dict(x, descargado_utc=ahora, revisado='') for x in filas]
    if nuevos:
        A = pd.concat([A, pd.DataFrame(nuevos, columns=COLS).astype(str).replace({'None': '', 'nan': ''})], ignore_index=True); A.to_csv(CSV, index=False)
    MARCA.write_text(hoy)
    print(f'dmh_pronosticos: {len(urls)} documentos en Publicaciones, {len(nuevos)} filas nuevas')


if __name__ == '__main__':
    main('--forzar' in sys.argv)
