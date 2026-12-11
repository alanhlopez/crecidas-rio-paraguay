# descargar_lumajava.py — niveles diarios publicados por Lumajava Hidrografía (lumajava.com.py), que reúne datos de la
# ANNP, la Prefectura General Naval y la DMH (lectura de las 07:00). Fuente SECUNDARIA: se guarda aparte y no se mezcla.
#
# Qué baja (una vez por día, en la primera corrida después de las 08:00 de Paraguay; ninguna página más de una vez por día):
#   - portada: las 39 estaciones del día, con la marca * (dato del día anterior) o ** (de días anteriores). La marca solo
#     existe acá, así que se guarda solo para la fecha del informe; los días anteriores quedan sin marca (ni buenos ni malos).
#     Se guarda en portada.csv (todas las estaciones, solo el valor del día): sirve de control cruzado diario.
#   - /nivel/<estacion>/: tabla de los últimos 30 días (fecha, nivel, variación publicada) y los puntos del gráfico de 90 días,
#     SOLO de las estaciones sin otra fuente (las que no están en DMH diaria, ANA ni INA: sobre todo las de la ANNP). Las
#     demás tienen su tabla de 30 días congelada desde la carga inicial (11/12/2026) y siguen por la portada.
# Dónde lo guarda (data/raw/lumajava/):
#   - <estacion>.csv          filas de la tabla: fecha, nivel_m, var_publicada (texto tal cual: +13, −08, E), var_cm,
#                             var_cierra (si/no/vacío: ¿la variación publicada coincide con nivel − nivel del día anterior
#                             de la misma tabla?), marca (E, *, **, combinadas), fecha_descarga.
#   - <estacion>_grafico.csv  puntos del gráfico (origen=grafico): fecha, nivel_m, fecha_descarga. Separados de la tabla.
#   - cambios.csv             valores ya guardados que Lumajava publicó distinto después. NUNCA se sobrescribe un valor
#                             guardado: la versión nueva va acá y se avisa en el resumen.
#   - descargas.csv           cada página pedida (fecha, estación, resultado), para no pedir dos veces la misma en el día.
#   - portada.csv             fecha del informe, estación, nivel, variación publicada, marca, fecha_descarga.
#   - estaciones.csv          metadatos: país, río, nombre en Lumajava, grupo en la portada, la misma estación en DMH/ANA/INA,
#                             y si se baja su página (otra_fuente vacía).
# No bloquea la cadena: con timeout por página y un tope total; si falla, imprime 'lumajava: ...' y sigue.
# Uso: python -m pipeline.descargar_lumajava [--forzar] [--cache CARPETA]
#   --forzar: ignora la hora y lo ya bajado hoy.  --cache: usa <CARPETA>/<estacion>.html (y portada.html) si existen.
import argparse
import html as H
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests

from pipeline.rutas import RAW

BASE = 'https://lumajava.com.py'
DIR = RAW / 'lumajava'
UA = {'User-Agent': 'crecidas-rio-paraguay (analisis no oficial; github.com/alanhlopez/crecidas-rio-paraguay)'}
PAUSA, TIMEOUT, TOPE = 4, 20, 300          # segundos entre páginas, por página, en total
HORA_MIN = 8                               # hora de Paraguay desde la que se descarga
PY = timezone(timedelta(hours=-3))         # Paraguay: UTC−3 fijo desde 2024

# slug: (río, DMH código o archivo propio, ANA código). Países y nombres salen de la portada.
META = {
    'saltos-del-guaira': ('Paraná', '', ''), 'puerto-tigre': ('Paraná', '', ''), 'ciudad-del-este': ('Paraná', '', ''),
    'encarnacion': ('Paraná', 'parana/DMH_Encarnacion.csv', ''), 'carmen-del-parana': ('Paraná', '', ''),
    'san-cosme-y-d': ('Paraná', '', ''), 'ayolas': ('Paraná', '2000086261', ''), 'coratei': ('Paraná', '', ''),
    'panchito-lopez': ('Paraná', '', ''), 'cerrito': ('Paraná', 'parana/DMH_Cerrito.csv', ''),
    'ita-cora': ('Paraná', '2000086288', ''), 'ita-piru': ('Paraná', 'parana/DMH_Ita_Piru.csv', ''),
    'paso-de-patria': ('Paraná', '2000086258', ''),
    'caceres': ('Paraguay', '', '66070004'), 'ladario': ('Paraguay', '', '66825000'), 'murtinho': ('Paraguay', '', '67100000'),
    'bahia-negra': ('Paraguay', '2000086033', ''), 'fuerte-olimpo': ('Paraguay', '2000086010', ''),
    'isla-margarita': ('Paraguay', 'estaciones/DMH_Isla_Margarita.csv', ''), 'vallemi': ('Paraguay', '2000086088', ''),
    'concepcion': ('Paraguay', '2000086134', ''), 'antequera': ('Paraguay', '', ''),
    'rosario': ('Paraguay', 'estaciones/DMH_Rosario.csv', ''), 'asuncion': ('Paraguay', '2000086218', ''),
    'ita-enramada': ('Paraguay', 'parana/DMH_Ita_Enramada.csv', ''), 'villeta': ('Paraguay', 'estaciones/67700000_Villeta.csv', ''),
    'alberdi': ('Paraguay', '2000086254', ''), 'pilar': ('Paraguay', '2000086255', ''), 'humaita': ('Paraguay', '2000086252', ''),
    'yguazu': ('Iguazú', '', ''), 'ituzaingo': ('Paraná', '', ''), 'ita-ibate': ('Paraná', '', ''), 'itati': ('Paraná', '', ''),
    'paso-de-la-patria': ('Paraná', '', ''), 'corrientes': ('Paraná', '', '68100000 (histórica, hasta 2024)'),
    'posadas': ('Paraná', '', ''), 'pozo-hondo': ('Pilcomayo', '', ''), 'villa-florida': ('Tebicuary', '', ''),
    'bermejo-gral-mansilla': ('Bermejo', '', ''),
}
# Estaciones con otra fuente diaria (DMH, ANA o INA): de estas solo se lee el valor del día en la portada.
INA = {'yguazu': '9', 'posadas': '14', 'ituzaingo': '15', 'ita-ibate': '16', 'itati': '17', 'paso-de-la-patria': '18', 'corrientes': '19'}
DMH_DIARIA = {'asuncion', 'bahia-negra', 'fuerte-olimpo', 'vallemi', 'concepcion', 'pilar', 'alberdi', 'humaita', 'ayolas',
              'ita-cora', 'paso-de-patria'}
ANA = {'caceres', 'ladario', 'murtinho'}


def otra_fuente(slug):
    return 'INA' if slug in INA else 'DMH' if slug in DMH_DIARIA else 'ANA' if slug in ANA else ''


COLS = ['fecha', 'nivel_m', 'var_publicada', 'var_cm', 'var_cierra', 'marca', 'fecha_descarga']


def num(t):
    return float(t.replace(',', '.'))


def var_cm(t):
    t = t.replace('−', '-').strip()
    return 0 if t == 'E' else (int(t) if re.fullmatch(r'[+-]?\d+', t) else None)


def leer_portada(s):
    """[{slug, nombre, pais, grupo, marca, nivel_m, var_publicada}] y la fecha del informe."""
    f = re.search(r'Nivel de ríos del (\d\d/\d\d/\d{4})', s)
    filas, grupo = [], ''
    for m in re.finditer(r'<h[23][^>]*>(.*?)</h[23]>|<tr>\s*<th scope="row"><span class="nvb-p">(\w+)</span><a class="nvb-el" '
                         r'href="/nivel/([^/]+)/">([^<]*)</a>(?:&nbsp;<span class="nvb-m">([^<]*)</span>)?</th>\s*'
                         r'<td class="n">([^<]*)</td>\s*<td class="v[^"]*">([^<]*)</td>', s, re.S):
        if m.group(1) is not None:
            grupo = re.sub(r'\s+', ' ', H.unescape(re.sub('<[^>]+>', ' ', m.group(1)))).strip(); continue
        filas.append(dict(slug=m.group(3), nombre=H.unescape(m.group(4)).strip(), pais=m.group(2), grupo=grupo,
                          marca=(m.group(5) or '').strip(), nivel_m=num(m.group(6)), var_publicada=H.unescape(m.group(7)).strip()))
    return (pd.to_datetime(f.group(1), dayfirst=True) if f else None), filas


def leer_estacion(s):
    """(filas de la tabla, puntos del gráfico, encabezado 'Informe del ... · lectura ...')."""
    t = s[s.find('<tbody'):s.find('</tbody>')]
    tabla = [(pd.to_datetime(f, dayfirst=True), num(n), H.unescape(v).strip()) for f, n, v in
             re.findall(r'<th scope="row">(\d\d/\d\d/\d{4})</th>\s*<td class="n">([\d,]+)</td>\s*<td class="v[^"]*">([^<]*)</td>', t)]
    graf = sorted({(pd.to_datetime(f, dayfirst=True), num(v)) for f, v in re.findall(r'data-f="(\d\d/\d\d/\d{4})" data-v="([\d,]+)"', s)})
    enc = re.search(r'Informe del [^<]*?lectura de las [^<]*', re.sub(r'<[^>]+>', ' ', s))
    return tabla, graf, (re.sub(r'\s+', ' ', H.unescape(enc.group(0))).strip() if enc else '')


def _fmt(d):
    return d.strftime('%Y-%m-%d')


def guardar(slug, tabla, graf, marca_hoy, fecha_informe, hoy):
    """Agrega fechas nuevas; si una fecha ya guardada viene distinta, la registra en cambios.csv. Devuelve (nuevas, cambios)."""
    cambios = []
    niveles = {d: n for d, n, _ in tabla}
    filas = []
    for d, n, v in tabla:
        vc = var_cm(v)
        ant = niveles.get(d - pd.Timedelta(days=1))
        cierra = '' if (ant is None or vc is None) else ('si' if round((n - ant) * 100) == vc else 'no')
        marca = ('E' if v == 'E' else '') + (marca_hoy if d == fecha_informe else '')
        filas.append(dict(fecha=_fmt(d), nivel_m=n, var_publicada=v, var_cm='' if vc is None else str(vc), var_cierra=cierra, marca=marca, fecha_descarga=hoy))
    nuevas = 0
    for nombre, nuevo, claves in [(f'{slug}.csv', pd.DataFrame(filas, columns=COLS), ['nivel_m', 'var_publicada']),
                                  (f'{slug}_grafico.csv', pd.DataFrame([dict(fecha=_fmt(d), nivel_m=n, fecha_descarga=hoy) for d, n in graf],
                                                                       columns=['fecha', 'nivel_m', 'fecha_descarga']), ['nivel_m'])]:
        f = DIR / nombre
        viejo = pd.read_csv(f, dtype=str, keep_default_na=False) if f.exists() else pd.DataFrame(columns=nuevo.columns)
        ya = viejo.set_index('fecha')
        for _, r in nuevo.iterrows():
            if r.fecha in ya.index:
                for c in claves:
                    a, b = ya.at[r.fecha, c], r[c]
                    if (num(a) != b) if c == 'nivel_m' else (a != b):
                        cambios.append(dict(estacion=slug, origen='grafico' if 'grafico' in nombre else 'tabla', fecha=r.fecha,
                                            campo=c, guardado=a, publicado=b, fecha_descarga=hoy))
        agregar = nuevo[~nuevo.fecha.isin(ya.index)]
        nuevas += len(agregar) if 'grafico' not in nombre else 0
        if len(agregar):
            pd.concat([viejo, agregar.astype(str).replace({'None': '', 'nan': ''})]).sort_values('fecha').to_csv(f, index=False)
    if cambios:
        fc = DIR / 'cambios.csv'
        pd.DataFrame(cambios).to_csv(fc, mode='a', header=not fc.exists(), index=False)
    return nuevas, cambios


def guardar_portada(port, fecha_informe, hoy):
    f = DIR / 'portada.csv'
    nuevo = pd.DataFrame([dict(fecha=_fmt(fecha_informe) if fecha_informe is not None else '', estacion=p['slug'], nivel_m=p['nivel_m'],
                               var_publicada=p['var_publicada'], marca=p['marca'], fecha_descarga=hoy) for p in port])
    viejo = pd.read_csv(f, dtype=str, keep_default_na=False) if f.exists() else nuevo.iloc[:0].astype(str)
    clave = viejo.fecha + '|' + viejo.estacion
    nuevo = nuevo[~(nuevo.fecha + '|' + nuevo.estacion).isin(clave)]
    if len(nuevo):
        pd.concat([viejo, nuevo.astype(str)]).to_csv(f, index=False)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--forzar', action='store_true'); ap.add_argument('--cache')
    a = ap.parse_args(argv or [])
    ahora = datetime.now(PY); hoy = ahora.strftime('%Y-%m-%d')
    DIR.mkdir(parents=True, exist_ok=True)
    flog = DIR / 'descargas.csv'
    log = pd.read_csv(flog, dtype=str) if flog.exists() else pd.DataFrame(columns=['fecha_descarga', 'pagina', 'resultado'])
    pedidas = set(log.loc[log.fecha_descarga == hoy, 'pagina'])
    if not a.forzar and ahora.hour < HORA_MIN:
        print(f'lumajava: todavía no ({ahora:%H:%M}; se baja desde las {HORA_MIN}:00)'); return {'fallas': []}
    if not a.forzar and 'portada' in pedidas:
        print('lumajava: ya se bajó hoy'); return {'fallas': []}
    t0, sesion, nuevo_log, fallas = time.time(), requests.Session(), [], []

    def pedir(pagina, url):
        if a.cache and Path(a.cache, f'{pagina}.html').exists():
            nuevo_log.append(dict(fecha_descarga=hoy, pagina=pagina, resultado='cache')); return Path(a.cache, f'{pagina}.html').read_text()
        if time.time() - t0 > TOPE:
            raise TimeoutError(f'tope de {TOPE} s')
        if nuevo_log: time.sleep(PAUSA)
        try:
            r = sesion.get(url, headers=UA, timeout=TIMEOUT); r.raise_for_status()
            nuevo_log.append(dict(fecha_descarga=hoy, pagina=pagina, resultado=f'HTTP {r.status_code}'))
            if a.cache: Path(a.cache, f'{pagina}.html').write_text(r.text)
            return r.text
        except requests.RequestException as e:
            nuevo_log.append(dict(fecha_descarga=hoy, pagina=pagina, resultado=f'error: {type(e).__name__}')); raise

    total_nuevas, total_cambios = 0, []
    try:
        fecha_informe, port = leer_portada(pedir('portada', BASE + '/'))
        if len(port) < 30: raise ValueError(f'portada con {len(port)} estaciones (se esperaban 39): ¿cambió el sitio?')
        if fecha_informe is not None and _fmt(fecha_informe) != hoy:
            print(f'lumajava: AVISO el informe de la portada es del {fecha_informe:%d/%m/%Y}, no de hoy')
        meta = pd.DataFrame([dict(slug=p['slug'], nombre_lumajava=p['nombre'], pais=p['pais'], rio=META.get(p['slug'], ('?',))[0],
                                  grupo_lumajava=p['grupo'], dmh=META.get(p['slug'], ('', '', ''))[1], ana=META.get(p['slug'], ('', '', ''))[2],
                                  ina=INA.get(p['slug'], ''), otra_fuente=otra_fuente(p['slug']))
                             for p in port])
        meta.to_csv(DIR / 'estaciones.csv', index=False)
        guardar_portada(port, fecha_informe, hoy)
        for p in port:
            if p['slug'] in pedidas or otra_fuente(p['slug']): continue
            try:
                tabla, graf, enc = leer_estacion(pedir(p['slug'], f"{BASE}/nivel/{p['slug']}/"))
                if not tabla: raise ValueError('tabla vacía')
                fi = max(d for d, _, _ in tabla)
                n, c = guardar(p['slug'], tabla, graf, p['marca'], fi, hoy)
                total_nuevas += n; total_cambios += c
            except TimeoutError:
                raise
            except Exception as e:  # una estación que falla no frena a las demás
                fallas.append(p['slug']); print(f"lumajava: AVISO {p['slug']}: {type(e).__name__}: {e}")
    except Exception as e:
        print(f'lumajava: AVISO descarga incompleta ({type(e).__name__}: {e}); la cadena sigue con lo que había')
        fallas.append('lumajava')
    finally:
        if nuevo_log:
            pd.concat([log, pd.DataFrame(nuevo_log)]).to_csv(flog, index=False)
    print(f'lumajava: {len([x for x in nuevo_log if x["pagina"] != "portada"])} páginas de estación leídas, {total_nuevas} días nuevos, '
          f'{len(total_cambios)} valores publicados distinto de lo guardado ({time.time() - t0:.0f} s)')
    for c in total_cambios[:20]:
        print(f"lumajava: AVISO cambió {c['estacion']} {c['fecha']} ({c['origen']}, {c['campo']}): guardado {c['guardado']}, ahora {c['publicado']}")
    return {'fallas': fallas}


if __name__ == '__main__':
    main(sys.argv[1:])
