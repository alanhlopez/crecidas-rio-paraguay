"""Historia completa de estaciones convencionales de la DMH (vermas_convencional.php), en tandas nocturnas.

Decidido el 14/12/2026: una estación por vez, 3 s de pausa entre pedidos, solo entre las 22:00 y las 6:00 (hora local);
fuera de ese horario espera. Se puede cortar y retomar: guarda cada página apenas la lee y anota la última página hecha.
Orden: Concepción, Bahía Negra, Pilar, Fuerte Olimpo, Vallemí. Nada de esto entra al modelo ni a la web hasta revisar el
control (rachas de 3+ días iguales, saltos, duplicados; Bahía Negra DMH vs ANA en todo el período común).
Salida: data/raw/dmh_historia/<codigo>_<nombre>.csv (pagina, fecha, texto tal como viene, nivel_m) y progreso.json.
Uso: PYTHONPATH=scripts python experimentos/dmh_historia/bajar_historia.py [--ya]   (--ya: no esperar la noche)
"""
import csv
import json
import sys
import time
from datetime import datetime

import requests

from pipeline.descargar_dmh import leer_pagina
from pipeline.rutas import ROOT

PAUSA = 3.0
DEST = ROOT / 'data' / 'raw' / 'dmh_historia'
ORDEN = [('2000086134', 'Concepcion', 2854), ('2000086033', 'Bahia_Negra', 2291), ('2000086255', 'Pilar', 2311),
         ('2000086010', 'Fuerte_Olimpo', 1380), ('2000086088', 'Vallemi', 1345)]   # páginas medidas el 14/12/2026 (crecen ~1 cada 15 días)


def de_noche():
    h = datetime.now().hour; return h >= 22 or h < 6


def main(ya=False):
    DEST.mkdir(parents=True, exist_ok=True); fp = DEST / 'progreso.json'
    prog = json.load(open(fp)) if fp.exists() else {}
    s = requests.Session()
    for code, nm, total in ORDEN:
        f = DEST / f'{code}_{nm}.csv'; p = prog.get(code, {}).get('ultima_pagina', 0) + 1
        vacias = 0
        while True:
            if not ya and not de_noche():
                print(f'{datetime.now():%d/%m %H:%M} fuera del horario nocturno; espero', flush=True)
                while not de_noche(): time.sleep(300)
            try:
                filas = leer_pagina(s, code, p)
            except Exception as e:
                print(f'{nm} pág {p}: error {e}; reintento en 60 s', flush=True); time.sleep(60); continue
            time.sleep(PAUSA)
            if not filas:
                vacias += 1
                if vacias >= 3 and p > total - 5: break      # fin de la serie (3 páginas vacías seguidas al final)
                p += 1; continue
            vacias = 0; nuevo = not f.exists()
            with open(f, 'a', newline='') as fh:
                w = csv.writer(fh)
                if nuevo: w.writerow(['pagina', 'fecha', 'texto', 'nivel_m'])
                for t, v, txt in filas: w.writerow([p, t.date().isoformat(), txt, '' if v is None else v])
            prog[code] = dict(estacion=nm, ultima_pagina=p, actualizado=datetime.now().isoformat(timespec='seconds'))
            json.dump(prog, open(fp, 'w'), indent=1)
            if p % 100 == 0: print(f'{datetime.now():%d/%m %H:%M} {nm}: página {p} de ~{total} ({filas[-1][0].date()})', flush=True)
            p += 1
        prog[code]['terminada'] = True; json.dump(prog, open(fp, 'w'), indent=1)
        print(f'{datetime.now():%d/%m %H:%M} {nm}: terminada en la página {p - 1}', flush=True)


if __name__ == '__main__':
    main('--ya' in sys.argv)
