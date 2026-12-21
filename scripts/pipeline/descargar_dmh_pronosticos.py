# descargar_dmh_pronosticos.py — pronósticos de nivel publicados por la DMH (uso INTERNO: no va a la web ni al modelo).
#   - "Pronóstico Hidrológico, DD de mes de AAAA" (Boletin_hidrologico_*.pdf): semanal, niveles a +7 y +14 días con ±20 cm.
#   - "Informe de monitoreo y perspectivas hidrológicas" (Informe_Hidrologico_Crecidas_*.pdf): ocasional, +7 días con rango.
#   - "Boletín de pronóstico hidrológico subestacional río Paraguay" (Boletin_Pronostico_RioParaguay_*.pdf, desde el 17/12/2026):
#     pronóstico diario a 7 días por puerto, rango al día 7, máximo y su fecha, categoría prevista y umbrales P85/P90/P95/P99.
#     Además de las filas de pronosticos.csv, cada uno se guarda entero en data/raw/dmh_pronosticos/subestacional/AAAA-MM-DD.json.
#     La web lo usa solo si pasa los controles de pipeline/boletin_dmh.py.
# Una vez por día revisa https://www.meteorologia.gov.py/publicaciones/ y baja solo los PDF nuevos (un pedido por PDF).
#   data/raw/dmh_pronosticos/pdf/          los PDF tal como se publicaron (nunca se reemplazan)
#   data/raw/dmh_pronosticos/pronosticos.csv  una fila por (documento, estación, fecha objetivo), extraída con pdftotext;
#                                          'revisado' queda vacío hasta revisarlo a mano (el formato del PDF puede cambiar).
# Uso: python -m pipeline.descargar_dmh_pronosticos [--forzar]
import re
import subprocess
import sys
import time
from datetime import date, datetime, timedelta, timezone

import pandas as pd
import requests

from pipeline.rutas import ROOT

PUB = 'https://www.meteorologia.gov.py/publicaciones/'
HEADERS = {'User-Agent': 'Mozilla/5.0 (compatible; crecidas-rio-paraguay/1.0; datos publicos)'}
DIR = ROOT / 'data' / 'raw' / 'dmh_pronosticos'; PDF = DIR / 'pdf'; CSV = DIR / 'pronosticos.csv'; MARCA = DIR / 'ultima_revision.txt'
PATRON = re.compile(r'https://www\.meteorologia\.gov\.py/wp-content/uploads/\d{4}/\d{2}/((?:Boletin_hidrologico|Informe_Hidrologico_Crecidas|Boletin_Pronostico_RioParaguay)[^"\'<>\s]*\.pdf)', re.I)
SUB = DIR / 'subestacional'
PUERTOS = ['Bahía Negra', 'Fuerte Olimpo', 'Vallemí', 'Concepción', 'Puerto Rosario', 'Asunción', 'Villeta', 'Alberdi', 'Pilar']
CAT = {'NORMAL': 'Normal', 'VIGILANCIA': 'Vigilancia', 'ALERTA': 'Alerta', 'CRÍTICO': 'Crítico', 'CRITICO': 'Crítico', 'DESASTRE': 'Desastre'}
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


def leer_subestacional(t, doc):
    """Boletín subestacional (17/12/2026 en adelante). Devuelve el boletín entero (dict) o None si no se reconoce el formato."""
    em = re.search(r'Emisi[oó]n:\s*(\d{2})/(\d{2})/(\d{4})\s*\|\s*Horizonte de pron[oó]stico:\s*(\d+) d[ií]as \(hasta (\d{2})/(\d{2})/(\d{4})\)', t)
    if not em: return None
    emi = date(int(em.group(3)), int(em.group(2)), int(em.group(1))); hasta = date(int(em.group(7)), int(em.group(6)), int(em.group(5)))
    nom = '|'.join(re.escape(p) for p in PUERTOS); P = {}
    # 1) tabla: nivel actual, pronóstico +7d, rango +7d, cambio, máximo pronosticado, su fecha y categoría (12 d)
    for m in re.finditer(rf'^\s*({nom})\s+(\d+\.\d+)\s+(\d+\.\d+)\s+(\d+\.\d+)\s+(\d+\.\d+)\s+([+-]\d+\.\d+)\s+(\d+\.\d+)\s+(\d{{2}})/(\d{{2}})\s+([A-ZÁÉÍÓÚ]+)', t, re.M):
        mm = int(m.group(9)); y = emi.year + (1 if mm < emi.month else 0)
        P[m.group(1)] = dict(nivel_actual_m=float(m.group(2)), pronostico_7d_m=float(m.group(3)), rango_7d_m=[float(m.group(4)), float(m.group(5))],
                             cambio_7d_m=float(m.group(6)), maximo_m=float(m.group(7)), fecha_maximo=date(y, mm, int(m.group(8))).isoformat(),
                             categoria_prevista=CAT.get(m.group(10).upper()), diario=None, umbrales={'P85': None, 'P90': None, 'P95': None, 'P99': None})
    # 2) evolución diaria pronosticada (+1d a +7d)
    a = t.find('Evolución diaria pronosticada'); b = t.find('Onda de crecida', a)
    for m in re.finditer(rf'^\s*({nom})\s+((?:\d+\.\d+\s+){{6}}\d+\.\d+)\s*$', t[a:b], re.M):
        if m.group(1) in P: P[m.group(1)]['diario'] = [float(x) for x in m.group(2).split()]
    # 3) umbrales, en los gráficos por puerto (páginas 3 a 5); el valor puede quedar en la línea siguiente
    lin = t[t.find('Tramo Alto'):].splitlines(); act = None
    for i, l in enumerate(lin):
        s = l.strip()
        if s in PUERTOS: act = s; continue
        for m in re.finditer(r'(Vigilancia|Alerta|Cr[ií]tico|Desastre) \((P\d\d)\):\s*(\d+\.\d+)?', l):
            v = m.group(3)
            if v is None and i + 1 < len(lin):
                n = re.match(r'^\s*(\d+\.\d+) m', lin[i + 1]); v = n.group(1) if n else None
            if act in P and v is not None: P[act]['umbrales'][m.group(2)] = float(v)
    nota = re.search(r'NOTA:\s*([^\n]+)', t)
    return dict(documento=doc, emision=emi.isoformat(), hasta=hasta.isoformat(), nota=nota.group(1).strip() if nota else None, puertos=P)


def procesar(pdf, url=None):
    t = texto(pdf); doc = pdf.name
    if doc.lower().startswith('boletin_pronostico'):
        B = leer_subestacional(t, doc)
        if not B or not B['puertos']: return []
        B['url'] = url; SUB.mkdir(parents=True, exist_ok=True)
        import json; json.dump(B, open(SUB / f"{B['emision']}.json", 'w'), ensure_ascii=False, indent=1)
        emi = date.fromisoformat(B['emision']); filas = []
        for p, x in B['puertos'].items():
            for i, v in enumerate(x['diario'] or []):
                f = emi + timedelta(days=i + 1)
                filas.append(dict(documento=doc, tipo='boletín subestacional', emitido=emi, datos_al=emi, estacion=p, nivel_al_emitir_m=x['nivel_actual_m'],
                                  fecha_objetivo=f, nivel_pronosticado_m=v, rango_min_m=x['rango_7d_m'][0] if i == 6 else None, rango_max_m=x['rango_7d_m'][1] if i == 6 else None))
        return filas
    return leer_boletin(t, doc) if doc.lower().startswith('boletin') else leer_informe(t, doc)


def boletines_directos():
    """Los boletines de pronóstico (Boletin_Pronostico_RioParaguay_AAAAMMDD[-n].pdf) no aparecen en Publicaciones (el del 17/12
    llegó por enlace directo). Se prueba la dirección esperada del de hoy y el de ayer, solo si todavía no está guardado: a lo sumo
    6 consultas livianas (HEAD) por corrida, con pausa. Corre en cada corrida, no una vez por día, para levantarlo apenas salga."""
    out = {}
    for d in (date.today(), date.today() - timedelta(days=1)):
        if (SUB / f'{d.isoformat()}.json').exists(): continue
        for suf in ('', '-1', '-2'):
            nombre = f'Boletin_Pronostico_RioParaguay_{d:%Y%m%d}{suf}.pdf'
            url = f'https://www.meteorologia.gov.py/wp-content/uploads/{d:%Y/%m}/{nombre}'
            try: r = requests.head(url, headers=HEADERS, timeout=40, allow_redirects=True)
            except requests.RequestException: continue
            finally: time.sleep(2)
            if r.status_code == 200: out[nombre] = url; break
    return out


def main(forzar=False):
    DIR.mkdir(parents=True, exist_ok=True); PDF.mkdir(exist_ok=True)
    hoy = date.today().isoformat()
    directos = boletines_directos()
    if directos: print('dmh_pronosticos: boletín de pronóstico encontrado por dirección directa: ' + ', '.join(directos))
    revisado = not forzar and MARCA.exists() and MARCA.read_text().strip() == hoy
    if revisado and not directos:
        print('dmh_pronosticos: ya se revisó hoy'); return
    urls = dict(directos)
    if not revisado:
        r = requests.get(PUB, headers=HEADERS, timeout=90); r.raise_for_status()
        urls.update({m.group(1): m.group(0) for m in PATRON.finditer(r.text)})
    A = pd.read_csv(CSV, dtype=str) if CSV.exists() else pd.DataFrame(columns=COLS)
    nuevos = []
    for nombre, url in sorted(urls.items()):
        f = PDF / nombre
        if not f.exists():
            time.sleep(3); g = requests.get(url, headers=HEADERS, timeout=180); g.raise_for_status(); f.write_bytes(g.content)
        if nombre in set(A.documento): continue
        filas = procesar(f, url)
        if not filas: print(f'dmh_pronosticos: AVISO no se pudo leer la tabla de {nombre} (¿cambió el formato?)'); continue
        ahora = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        nuevos += [dict(x, descargado_utc=ahora, revisado='') for x in filas]
    if nuevos:
        A = pd.concat([A, pd.DataFrame(nuevos, columns=COLS).astype(str).replace({'None': '', 'nan': ''})], ignore_index=True); A.to_csv(CSV, index=False)
    if not revisado: MARCA.write_text(hoy)
    print(f'dmh_pronosticos: {len(urls)} documentos en Publicaciones, {len(nuevos)} filas nuevas')


if __name__ == '__main__':
    main('--forzar' in sys.argv)
