"""Rutas del proyecto. Todo se resuelve desde la raíz del repo, así los scripts corren desde cualquier carpeta."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / 'data' / 'raw'
PROC = ROOT / 'data' / 'processed'
FORECASTS = ROOT / 'data' / 'forecasts'
WEB = ROOT / 'web'
WEB_DATA = WEB / 'data'

ASU = RAW / 'asuncion' / 'nivel_rio_asuncion_1904_2026.csv'
EST = RAW / 'estaciones'
PAR = RAW / 'parana'
OTROS = RAW / 'otros'
ONI = OTROS / 'oni_noaa.txt'
COR_EXT = PAR / '68100000_Corrientes_extendida.csv'


def estacion(codigo: str) -> Path:
    """Archivo de una estación ANA por código (<código>_<nombre>.csv en data/raw/estaciones)."""
    f = sorted(EST.glob(f'{codigo}_*.csv'))
    if not f:
        raise FileNotFoundError(f'No hay archivo para la estación {codigo} en {EST}')
    return f[0]
