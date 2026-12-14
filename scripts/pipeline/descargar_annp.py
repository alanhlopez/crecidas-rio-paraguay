# descargar_annp.py — planilla diaria "Nivel de los Ríos" de la ANNP (https://annp.gov.py/?page_id=1421). Uso INTERNO:
# no va al modelo ni a la web. Es la planilla que la DMH republica (al 11/12/2026, mismos valores al centímetro en las
# estaciones de Paraguay); trae además Coímbra (Brasil, entre Ladário y Bahía Negra), San Antonio (Cuiabá), Río Yguazú,
# Pdte. Franco y Capanema. Lectura de las 07:15 según la propia planilla. Sale los días hábiles y con atraso irregular.
# El índice lista PDF en Google Drive; se bajan solo los que faltan (a lo sumo MAX por corrida, con pausa).
#   data/raw/annp/niveles.csv   una fila por (planilla, estación). La variación viene sin signo: la flecha (↑ ↓ =) es un
#                               ícono que pdftotext no lee; queda como 'variacion_cm_sin_signo'.
#   data/raw/annp/pdf/          copia local de los PDF (no va al repositorio: .gitignore)
#   data/raw/annp/pdf_lista.csv  nombre, fecha, id de Drive, tamaño y sha256 de cada PDF bajado, para verificarlos después
# Uso: python -m pipeline.descargar_annp [--todo]   (--todo: sin tope por corrida, para la historia 2025–2026)
import hashlib
import re
import subprocess
import sys
import time
from datetime import datetime, timezone

import pandas as pd
import requests

from pipeline.rutas import ROOT

INDICE = 'https://annp.gov.py/include/listar_documentos.php?archivo=niveles_de_los_rios'
HEADERS = {'User-Agent': 'Mozilla/5.0 (compatible; crecidas-rio-paraguay/1.0; datos publicos)'}
DIR = ROOT / 'data' / 'raw' / 'annp'; PDF = DIR / 'pdf'; CSV = DIR / 'niveles.csv'; LISTA = DIR / 'pdf_lista.csv'
MAX, PAUSA = 5, 3
COLS = ['fecha_planilla', 'estacion', 'km', 'rio', 'nivel_m', 'variacion_cm_sin_signo', 'ultima_actualizacion', 'horario', 'texto', 'descargado_utc']
FILA = re.compile(r'^\s*(.+?)\s{2,}(\d+|S/KM)\s+(.+?)\s{2,}(-?\d+[.,]\d+|S/D|S/E)\s+(?:(\d+)\s+)?(\d{1,2}/\d{1,2}/\d{4}|S/D)\s*$')


def indice(s):
    t = s.get(INDICE, headers=HEADERS, timeout=60).text
    out = {}
    for m in re.finditer(r"href='https://drive\.google\.com/file/d/([\w-]+)/[^']*'[^>]*>[^<]*?(\d{2}/\d{2}/\d{4})", t):
        out.setdefault(datetime.strptime(m.group(2), '%d/%m/%Y').date().isoformat(), m.group(1))
    return out


def bajar(s, fid, dest):
    u = f'https://drive.google.com/uc?export=download&id={fid}'
    r = s.get(u, headers=HEADERS, timeout=120)
    if r.content[:4] != b'%PDF':   # archivo grande: Drive pide confirmar
        tok = re.search(r'name="uuid" value="([^"]+)"', r.text)
        r = s.get('https://drive.usercontent.google.com/download', params=dict(id=fid, export='download', confirm='t', uuid=tok.group(1) if tok else ''), headers=HEADERS, timeout=300)
    if r.content[:4] != b'%PDF': raise RuntimeError(f'Drive no devolvió un PDF ({fid})')
    dest.write_bytes(r.content)


FILA_RAW = re.compile(r'^(.+?) (\d+|S/KM) (.+?) (-?\d+[.,]\d+|S/D|S/E)(?: [₌=↑↓])?(?: (\d+))? (\d{1,2}/\d{1,2}/\d{4}|S/D)$')


def leer_raw(t, fecha, hor):
    """Respaldo para planillas cuyo diseño desordena las columnas con -layout (jul–sep 2025): en -raw cada fila sale entera
    o partida en dos líneas (nombre…nivel / estado, variación, fecha), que se unen."""
    lin = [l.strip() for l in t.splitlines() if l.strip()]; filas = []; i = 0
    while i < len(lin):
        l = lin[i]
        if i + 1 < len(lin) and re.search(r'(-?\d+[.,]\d+|S/D|S/E)$', l) and re.match(r'^[₌=↑↓]?\s*\d*\s*(\d{1,2}/\d{1,2}/\d{4}|S/D)$', lin[i + 1]):
            l = l + ' ' + lin[i + 1]; i += 1
        m = FILA_RAW.match(re.sub(r'\s+', ' ', l))
        if m and not m.group(1).lower().startswith('estaci'):
            nv = m.group(4)
            filas.append(dict(fecha_planilla=fecha, estacion=m.group(1).strip(), km=m.group(2), rio=m.group(3).strip(),
                              nivel_m='' if nv.startswith('S/') else float(nv.replace(',', '.')), variacion_cm_sin_signo=m.group(5) or '',
                              ultima_actualizacion=m.group(6), horario=hor, texto=l + ' [raw]'))
        i += 1
    return filas


def leer(pdf, fecha):
    t = subprocess.run(['pdftotext', '-layout', str(pdf), '-'], capture_output=True, text=True, check=True).stdout
    hor = re.search(r'Horario:\s*([\d:]+\s*[AP]M)', t); filas = []
    for l in t.splitlines():
        m = FILA.match(l)
        if not m or m.group(1).strip().lower().startswith('estaci'): continue
        nv = m.group(4)
        filas.append(dict(fecha_planilla=fecha, estacion=m.group(1).strip(), km=m.group(2), rio=m.group(3).strip(),
                          nivel_m='' if nv.startswith('S/') else float(nv.replace(',', '.')), variacion_cm_sin_signo=m.group(5) or '',
                          ultima_actualizacion=m.group(6), horario=hor.group(1) if hor else '', texto=re.sub(r'\s+', ' ', l.strip())))
    if len(filas) < 20:   # diseño que -layout desordena: probar -raw y quedarse con la lectura más completa
        raw = subprocess.run(['pdftotext', '-raw', str(pdf), '-'], capture_output=True, text=True, check=True).stdout
        alt = leer_raw(raw, fecha, hor.group(1) if hor else '')
        if len(alt) > len(filas): filas = alt
    return filas


def registrar_pdfs(I, sin_texto=()):
    """Agrega a pdf_lista.csv los PDF locales que todavía no figuran (en GitHub la carpeta empieza vacía: nunca se borran filas)."""
    L = pd.read_csv(LISTA, dtype=str) if LISTA.exists() else pd.DataFrame(columns=['archivo', 'fecha_planilla', 'drive_id', 'bytes', 'sha256', 'registrado_utc', 'sin_texto'])
    ya = set(L.archivo); filas = []
    for p in sorted(PDF.glob('*.pdf')):
        if p.name in ya: continue
        b = p.read_bytes()
        filas.append(dict(archivo=p.name, fecha_planilla=p.stem, drive_id=I.get(p.stem, ''), bytes=len(b), sha256=hashlib.sha256(b).hexdigest(),
                          registrado_utc=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), sin_texto='sí' if p.stem in sin_texto else ''))
    if filas: pd.concat([L, pd.DataFrame(filas).astype(str)], ignore_index=True).sort_values('fecha_planilla').to_csv(LISTA, index=False)


def main(todo=False):
    DIR.mkdir(parents=True, exist_ok=True); PDF.mkdir(exist_ok=True)
    s = requests.Session(); I = indice(s)
    A = pd.read_csv(CSV, dtype=str) if CSV.exists() else pd.DataFrame(columns=COLS)
    # una planilla que es solo imagen (pdftotext no saca filas) queda marcada en la lista y no se vuelve a bajar cada corrida
    L = pd.read_csv(LISTA, dtype=str) if LISTA.exists() else pd.DataFrame(columns=['fecha_planilla', 'sin_texto'])
    imagen = set(L.loc[L.get('sin_texto', pd.Series(dtype=str)).fillna('') == 'sí', 'fecha_planilla'])
    hechas = set(A.fecha_planilla) | imagen; faltan = sorted((f for f in I if f not in hechas), reverse=True)
    if not todo: faltan = faltan[:MAX]
    nuevas, errores, sin_texto = [], [], set()
    for f in faltan:
        p = PDF / f'{f}.pdf'
        try:
            if not p.exists(): bajar(s, I[f], p); time.sleep(PAUSA)
            filas = leer(p, f)
            if not filas: errores.append(f'{f}: sin filas (¿solo imagen?)'); sin_texto.add(f); continue
            ahora = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'); nuevas += [dict(x, descargado_utc=ahora) for x in filas]
        except Exception as e:
            errores.append(f'{f}: {e}')
    registrar_pdfs(I, sin_texto)
    if nuevas:
        A = pd.concat([A, pd.DataFrame(nuevas, columns=COLS).astype(str)], ignore_index=True).sort_values('fecha_planilla', kind='stable')
        A.to_csv(CSV, index=False)
    print(f'annp: {len(I)} planillas en el índice (última {max(I) if I else "—"}), {len({x["fecha_planilla"] for x in nuevas})} nuevas guardadas'
          + (f'; AVISO {len(errores)} con problemas: ' + '; '.join(errores[:3]) if errores else ''))


if __name__ == '__main__':
    main('--todo' in sys.argv)
