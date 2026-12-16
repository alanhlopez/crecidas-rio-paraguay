"""Huella (sha256) de los archivos de entrada, para poder reproducir exacto una proyección o un backtest.

- huella(archivos): {ruta relativa: {sha256, bytes, ultimo_dato}} de una lista de archivos.
- archivos_v2(): lo que lee el modelo v2 (Asunción, 9 estaciones ANA, el backtest guardado y el código del modelo).
- registrar_corrida(): agrega una línea a data/entradas/registro.jsonl con la huella corta (16 hex) de todos los datos crudos
  (data/raw/{asuncion,estaciones,parana,otros,lumajava,ina}), solo si algo cambió desde la línea anterior. La fecha de descarga de cada
  versión de un archivo es la 'corrida_utc' de la primera línea en que aparece su huella.
Con la huella completa de data/forecasts/AAAA-MM-DD.json se ubica en el historial de git la versión exacta de cada archivo.
"""
import hashlib
import json
import os
import subprocess
from datetime import datetime, timezone

from pipeline.rutas import ASU, PROC, RAW, ROOT, estacion

CARPETAS_CRUDAS = ['asuncion', 'estaciones', 'parana', 'otros', 'lumajava', 'ina']
REGISTRO = ROOT / 'data' / 'entradas' / 'registro.jsonl'


def _sha(f):
    h = hashlib.sha256()
    with open(f, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def _ultimo_dato(f):
    """Primer campo de la última línea no vacía (la fecha, en los CSV del proyecto)."""
    try:
        with open(f, 'rb') as fh:
            fh.seek(0, os.SEEK_END); n = fh.tell(); fh.seek(max(0, n - 4096))
            ult = [x for x in fh.read().decode('utf-8', 'replace').splitlines() if x.strip()][-1]
        return ult.split(',')[0].strip()[:32]
    except (OSError, IndexError):
        return None


def huella(archivos):
    return {str(f.relative_to(ROOT)): dict(sha256=_sha(f), bytes=f.stat().st_size, ultimo_dato=_ultimo_dato(f)) for f in archivos}


def archivos_v2():
    from modelo.proy_corto_v2 import UP
    codigo = [ROOT / 'scripts' / 'modelo' / n for n in ('proy_corto_v2.py', 'emitir_v2.py', 'registrar.py')]
    return [ASU] + [estacion(c) for c in UP] + [PROC / 'rangos_v2.csv', PROC / 'bt_v2.csv', PROC / 'bt_v2_ana1.csv'] + codigo


def commit():
    try:
        return subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, text=True).stdout.strip() or None
    except OSError:
        return None


def registrar_corrida():
    archivos = sorted(f for c in CARPETAS_CRUDAS for f in (RAW / c).glob('*') if f.is_file())
    corta = {str(f.relative_to(ROOT)): _sha(f)[:16] for f in archivos}
    anterior = None
    if REGISTRO.exists():
        lineas = REGISTRO.read_text().splitlines()
        if lineas:
            anterior = json.loads(lineas[-1])['archivos']
    if corta == anterior:
        print('entradas: sin cambios en los datos crudos')
        return False
    cambiados = sorted(k for k in corta if (anterior or {}).get(k) != corta[k])
    REGISTRO.parent.mkdir(parents=True, exist_ok=True)
    linea = dict(corrida_utc=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), commit_previo=commit(),
                 corrida_github=os.environ.get('GITHUB_RUN_ID'), cambiados=cambiados, archivos=corta)
    with open(REGISTRO, 'a') as fh:
        fh.write(json.dumps(linea, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(f'entradas: registradas ({len(cambiados)} archivos cambiados)')
    return True


def main():
    registrar_corrida()


if __name__ == '__main__':
    main()
