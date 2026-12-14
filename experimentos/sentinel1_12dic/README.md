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

## Sentinel-2 (13/12/2026; base 13/11/2026) — `s2.py`, reglas en su encabezado
Escenas L2A, 13:47 UTC (10:47 en Paraguay), cuadros 21JVN y 21JVM: sobre Asunción casi sin nubes (0,05 km² sin dato el
13/12). Agua: MNDWI (B03, B11) > 0, umbral fijo. Asunción: 1,92 m el 13/11 y 6,63 m el 13/12.

| Comparación (13/12, mapa a 6,63 m) | Todo el recorte | Abierto | Vegetación | Barrios densos | Lado Asunción |
|---|---|---|---|---|---|
| Mapa GLO-30 vs S2 | 40,1% | 57,0% | 35,4% | 1,0% | 21,6% |
| Mapa FABDEM vs S2 | 32,2% | 57,4% | 26,1% | 0,7% | 17,7% |
| S1 (12/12) vs S2 (13/12) | 50,7% | 63,0% | 46,2% | 1,8% | 30,7% |

- **S2 ve menos agua que S1**: 23,2 km² contra 41,6. De lo que ve S2, S1 ve casi todo (21,8 km²; solo S2, 1,4 km²); S1 ve
  además 19,8 km² que S2 no (14,2 en vegetación, 4,8 en zonas abiertas), con 30 horas de diferencia y el río 25 cm más alto
  para S2. El óptico pierde el agua bajo vegetación y entre plantas emergentes más que el radar: **S1 es la mejor referencia**.
- **Base 13/11** (río a 1,92 m): el mapa marca ~1 km² y S2 0,9 km² fuera del cauce permanente (lagunas y bañados). El ruido de
  fondo es chico.
- **De nuevo, en zonas abiertas GLO-30 y FABDEM empatan** (57,0 vs 57,4%). Donde difieren (vegetación, 35 vs 49 km² bajo
  agua según el mapa) los dos satélites ven poco. Ni S1 ni S2 deciden entre los dos terrenos.

## PRELIMINAR (no publicar): agua alrededor del Jejuí Guazú y del Aguaray Guazú (San Pedro), S2, franja de 3 km a cada lado del cauce
| Río | Franja | 13/11/2026 | 13/12/2026 | Sin dato por nubes el 13/12 |
|---|---|---|---|---|
| Jejuí Guazú | 1.827 km² | 69 km² | **312 km²** | 13,4% (el agua real puede ser más) |
| Aguaray Guazú (San Pedro) | 920 km² | 2 km² | **211 km²** | 3,5% |
Sin validar: MNDWI a ~30 m sobre reflectancias promediadas; puede contar suelo muy húmedo y arrozales. Es contexto, no una
medición de daño. El Aguaray Guazú del Chaco (otro río con el mismo nombre) quedó afuera.
