# Agua vista por radar (Sentinel-1, 12/12/2026) contra el mapa de zonas bajas a 6,38 m (14/12/2026)

Experimento aparte (no toca la web). Reglas fijadas antes de correrlo en el encabezado de `comparar.py`. Resultados en
`resultados/` (las máscaras no se guardan en el repo).

**Escena:** Sentinel-1C, S1C_IW_GRDH_1SDV_20261212T092000_20261212T092025_010739_0157E5, pasada **descendente**, órbita
relativa 141, **09:20 UTC (06:20 en Paraguay)**; polarizaciones **VV y VH**; producto RTC (gamma0 corregido por terreno, 10 m)
de Microsoft Planetary Computer, leído solo en el recorte del mapa. La DMH leyó 6,38 m ese día.
**Umbral:** Otsu sobre VV en dB en todo el recorte = **−9,13 dB** (VH: −15,99 dB). Es más alto que el valle del histograma
(~−13 dB): en terreno seco (FABDEM > 5 m sobre el nivel del agua) marca agua en el 1,5% de las celdas. Sensibilidad (no
elegida mirando el resultado): −12 dB (0,1% en terreno seco) y −15 dB (0,0%). Con −15 dB solo el 66% del cauce del río
queda como agua (superficie rugosa o celdas mezcladas con la orilla).
**Cauce permanente** (afuera de las dos máscaras): JRC GSW estacionalidad 12 meses + cauce del mapa + rellenos.
**Métrica:** área marcada por los dos / área marcada por alguno (la de asuncionyelrio.com).

## Resultado (VV, umbral de Otsu)

| Zona (WorldCover 2021) | Área | GLO-30 | FABDEM | Radar ve el agua |
|---|---|---|---|---|
| Todo el recorte | 268 km² | **57,8%** (modelo 46,3 km², radar 41,6) | **51,9%** (modelo 64,0 km²) | |
| Abierto | 50 km² | 60,0% | 62,7% | sí |
| Vegetación | 116 km² | 59,6% | 51,8% | poco (bajo árboles, no) |
| Barrios densos | 102 km² | 4,2% | 3,2% | no (rebote en paredes) |
| Solo lado Asunción | | 42,1% | 36,1% | |

Sensibilidad del umbral (todo el recorte / abierto): −12 dB → GLO-30 45,6 / 59,9%, FABDEM 36,3 / 56,5%; −15 dB → GLO-30
27,0 / 46,3%, FABDEM 20,5 / 39,9%.

## Lectura
- **Donde el radar ve bien (zonas abiertas), GLO-30 y FABDEM empatan** (60 vs 63% con Otsu; 60 vs 57% con −12 dB). La
  diferencia total a favor de GLO-30 sale de la vegetación: FABDEM saca los árboles, baja el terreno y marca 46 km² bajo
  agua ahí (GLO-30, 33 km²), donde el radar no puede ver agua bajo el follaje. Esa diferencia no dice cuál está bien.
- **En barrios densos el radar no sirve** (3–4% con los dos): no hay forma de validar el mapa ahí con esta imagen.
- Comparado con asuncionyelrio.com (36,6%, GLO-30 con cero 54,11 m sin pasar a EGM2008): nuestro lado Asunción da 42,1% con
  GLO-30 y 36,1% con FABDEM, con cero 53,32. Los recortes y umbrales no son los mismos: es una referencia, no una comparación
  exacta.
- **Con esta imagen no se puede decidir entre GLO-30 y FABDEM**: empatan donde el radar ve, y donde difieren el radar es ciego.

```
<python con rasterio y scipy> experimentos/sentinel1_12dic/comparar.py SALIDA [UMBRAL_VV_DB]
```
