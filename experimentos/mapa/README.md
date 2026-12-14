# Mapa de zonas bajas: cota del cero, terreno y validación (diciembre de 2026)

Estado (12/12/2026): **cota 53,32 m sobre EGM2008** (54,107 NMM − 0,79) y **terreno FABDEM** (decididos). Versión final lista
para revisar; no publicada.

## 1. Terreno
- El recorte que usaba la página es idéntico, celda por celda, al Copernicus GLO-30 (COP-DEM_GLO-30-DGED) del bucket público de
  AWS: cuadro S26 W058, tileVersion 01, procesamiento MCP_MOS_V5.44, archivos del 9/5/2022. Alturas sobre el geoide EGM2008.
- Exactitud vertical del cuadro contra 11.794 puntos ICESat: LE90 1,71 m, LE68 1,40 m (archivo ACM).
- Tomas del radar TanDEM-X que cubren el recorte (archivo SRC): 13/7/2011 (100%; río en Asunción 4,20 m), 14/9/2012 (99%;
  1,54 m), 17/10/2012 (32%; 1,08 m), 16/4/2011 (6%; 3,96 m).

## 2. El cauce a 54,0 m no sirve para probar la cota
Las 21.481 celdas de río de la máscara WBM tienen EDM = 10 (río editado) y valen 54,0 m (20.714), 54,5 o 55,0: son valores
puestos en la edición, en escalones de 0,5 m (las lagunas también: 54,0, 54,5, 55,0, 55,5, 57,0). Con el río en 1,5–4,2 m en
las tomas, la superficie del agua estaba 1,5–4 m más arriba de ese valor. No mide nada sobre la cota.

## 3. Cero del hidrómetro
Fuente: CEMIT-UNA, DMH-DINAC y FIUNA, «Informe de Medición de la Cota Cero del Puerto de Asunción», 28/9/2024
(https://cemit.una.py/wp-content/uploads/2024/10/InformeCeroHidroAsuncion_Prueba.pdf). GNSS RTK desde el punto RM #2 de la
DISERGEMIL y nivelación trigonométrica con estación total hasta la regla.
- Cero de la regla principal: **54,1073 m «NMM»** (valor histórico sin documentación: 54,04 m).
- Punto RM #2 (tabla 1): elipsoidal 93,83 m; «cota geoide» 76,48 m; «cota NMM» 78,651 m. Las alturas se transportaron
  en NMM. No dice a qué mareógrafo ni red se refiere «NMM».
- EGM2008 en RM #2 (grilla us_nga_egm08_25 de PROJ): N = 15,97 m → altura EGM2008 = 93,83 − 15,97 = **77,86 m**.
  **NMM − EGM2008 = +0,79 m** en ese punto. (EGM96 da N = 15,92). La «cota geoide» 76,48 m del informe implica N = 17,35 m,
  que no coincide con EGM2008 ni con EGM96: no sé qué modelo usó el equipo.
- Si esa diferencia vale para todo el recorte, el cero en el sistema del terreno sería 54,04 − 0,79 ≈ **53,25 m** (o 53,32 m
  con la medición de 2024). Con 54,04 el mapa pone el agua unos 0,7–0,8 m **más alta** de lo que corresponde: **exagera**.
- Confianza baja: un solo punto, un informe que se llama «prueba», la altura elipsoidal de RM #2 sin fuente, y el error propio
  del terreno (1,4–1,7 m) es mayor que el corrimiento.
- ¿Qué modelo da la «cota geoide» 76,48 m (N = 17,35 m)? Ninguno de los que pude calcular en RM #2 (interpolación bilineal):
  EGM2008 15,97; EGM96 15,92; GEOIDE-Ar16 (IGN Argentina, la grilla llega hasta acá) 16,16. EGM2008 vale 17,35 m recién
  ~35 km al oeste (−57,96°). No encontré un modelo geoidal oficial de Paraguay publicado. No cambia la conversión: se usa la
  altura elipsoidal 93,83 y la cota NMM 78,651 del informe, no su «cota geoide». Con GEOIDE-Ar16 la diferencia sería 0,98 m.
- Comparación directa con el terreno en los puntos del informe: RM #2 da −0,34 m (DEM − NMM); los demás puntos están
  en la Costanera y el muelle, donde el terreno de 2011–2012 no refleja los rellenos (el «punto de paso», hoy a 57,95 m, figura
  como laguna a 54,0 m). No sirven para la cota.

## 4. Prueba con Sentinel-2 (orilla observada contra el terreno)
`orilla_sentinel2.py`, `orilla_sentinel2.csv`: 18 imágenes sin nubes (2018–2026, río de −1,42 a 7,20 m). Resultado: **no
discrimina**. El agua visible en imágenes ópticas es solo la abierta (no la que está bajo árboles, camalotes o entre casas),
así que «lo pintado que se ve con agua» es bajo con cualquier cota (12–17% a 7,2 m). La parte que sí se puede medir (cuánto del
agua visible queda adentro del mapa) cambia apenas entre las dos cotas: 95% contra 94% del lado de Asunción a 7,20 m.
El radar (Sentinel-1) ve el agua bajo la vegetación: queda pendiente.

## 5. Validación por barrios (polígonos de OpenStreetMap, nivel 10)
Porcentaje de la superficie del barrio que el mapa pinta bajo el agua y conectado al río:

**Corrección (11/12):** Banco San Miguel y Bañado Tacumbú no tienen límite en OSM (la relación solo trae el punto central):
no entraron en estas cifras aunque la tabla los nombraba. Además, estas cifras incluían los rellenos de la Costanera pintados
como agua (en Chacarita eran 211 de 571 celdas a 7,88 m). Las cifras vigentes están en la sección 8.

| Zona | 7,58 m (pico 2019) cero 54,04 / 53,25 | 7,88 m (pico 2015) cero 54,04 / 53,25 |
|---|---|---|
| Chacarita (barrio Ricardo Brugada) | 31% / 28% | 32% / 29% |
| Bañado Norte (Banco San Miguel, Tablada Nueva, Santa Rosa, Zeballos Cué) | 21% / 17% | 22% / 19% |
| Tablada Nueva | 62% / 55% | 64% / 58% |
| Bañado Sur (Bañado Tacumbú, Republicano, Tacumbú, Itá Pytã Punta, Santa Ana) | 45% / 43% | 46% / 44% |
| Control: La Catedral / Villa Morra | 0% | 0% |
| Control: La Encarnación | 4% / 3% | 4% / 4% |

Fuentes de lo observado (sin extensión calle por calle): en 2019 se registraron familias afectadas en Bañado Norte, Bañado Sur,
Chacarita y Villa Cangrejo (Sajonia); Tablada Nueva se anegó en gran parte; a comienzos de junio de 2019 había 6.500
familias desplazadas en Bañado Sur, 4.404 en Bañado Norte y más de 1.800 en Chacarita (Municipalidad de Asunción, Agencia IP).
En 2015-16, unos 50.000 evacuados en Asunción. No encontré una activación de Copernicus EMS ni un mapa de UNOSAT para Asunción
en 2015-16 o 2019.
Lectura: el mapa marca las zonas que se sabe que se inundaron y deja secos el centro y Villa Morra, con cualquiera de las dos
cotas. La diferencia entre cotas (2 a 7 puntos por barrio a estos niveles) es más chica de lo que permiten juzgar las fuentes
disponibles. **Esta validación no dice cuál cota es la correcta.**

## 6. Superficie (km², sin el cauce permanente)
| Nivel | cero 54,04: Asunción / Chaco / sin conexión | cero 53,25*: Asunción / Chaco / sin conexión |
|---|---|---|
| 5,50 m | 13,3 / 32,3 / 6,8 | 10,7 / 19,8 / 12,4 |
| 6,08 m | 15,1 / 42,1 / 3,4 | 12,9 / 31,8 / 6,4 |
| 7,88 m | 18,5 / 63,9 / 1,1 | 17,2 / 56,2 / 2,4 |
| 8,00 m | 18,7 / 64,6 / 1,2 | 17,5 / 57,1 / 2,4 |
\* calculado con 53,32 (medición 2024 − 0,79).

## 7. Otras limitaciones encontradas
- Rellenos posteriores a 2012 (avenidas costaneras, partes de la bahía) figuran como laguna aplanada a 54–55 m: el mapa los
  pinta como agua. Intenté detectarlos con Sentinel-2 (celdas «agua» en el DEM que están secas con el río alto) y el resultado
  es ruidoso (marca orillas con vegetación y no capta bien las avenidas angostas): no se usa; se avisa en el texto.

## 8. Rellenos y FABDEM (11/12/2026)
**Rellenos:** `relleno_osm.py` → `data/mapa/relleno_costaneras.geojson` (1,43 km², 1.660 celdas). OSM no tiene un polígono de
relleno: se usan las calzadas de las costaneras (Costanera José Asunción Flores, Avenida Costanera, Costanera Dra. Serafina
Dávalos, Avenida Costanera Sur, Costanera Hermann Guggiari, Costanera Gral. Patricio Escobar; 118 tramos, highway=trunk)
con 40 m a cada lado, más 8 parques sobre terreno ganado (ver `experimentos/capturas/mapa/relleno_poligonos.png`).
Consulta guardada: `osm_costaneras_2026-12-11.json`. En el mapa van en gris, sin cálculo de agua ni km²; para la conexión con
el río se usa igual la altura del DEM (no se supone que el terraplén frena el agua).

**FABDEM V1-2** (Hawker et al. 2022; Universidad de Bristol/Fathom): cuadro S26W058 leído directo del zip oficial de
data.bris.ac.uk. Misma grilla que GLO-30 (verificado). Licencia CC BY-NC-SA 4.0: uso no comercial, atribución, y lo derivado
(el JSON del terreno) se tiene que publicar con la misma licencia. FABDEM − GLO-30 en el recorte: mediana 0, p5 −2,4 m,
p95 +0,4 m, media −0,31 m.

`comparar_fabdem.py`, cero 53,32, % de la zona bajo el agua conectada al río (sin cauce ni rellenos):

| Zona | 6,08 m GLO-30 / FABDEM | 7,88 m GLO-30 / FABDEM |
|---|---|---|
| Chacarita (Ricardo Brugada) | 12% / 19% | 19% / 27% |
| Bañado Norte (Tablada Nueva, Santa Rosa, Zeballos Cué) | 10% / 17% | 17% / 23% |
| Tablada Nueva | 34% / 55% | 53% / 63% |
| Bañado Sur (Republicano, Tacumbú, Itá Pytã Punta, Santa Ana) | 29% / 39% | 40% / 43% |
| Control: Catedral + Villa Morra | 0% / 0% | 0% / 0% |
| Control: La Encarnación | 0% / 1% | 1% / 1% |

Superficie (km², lado Asunción / lado Chaco / sin conexión), cero 53,32: GLO-30 6,08 m 12 / 32 / 6,3; 7,88 m 16 / 56 / 2,4.
FABDEM 6,08 m 16 / 43 / 2,9; 7,88 m 19 / 69 / 0,1.

## 9. Validación con la crecida de diciembre de 2026 (río 5,3–6,08 m entre el 7 y el 11/12)
Los reportes (Municipalidad, SEN vía prensa, EFE) nombran barrios, pero **no dan extensión ni familias por barrio**: sirven
para ver si el mapa marca agua donde nadie reporta nada, no para validar porcentajes. FABDEM, cero 53,32, río en 6,08 m:

| Barrio (OSM) | % que pinta | Reportes |
|---|---|---|
| Santa Ana | 74% | nombrado (Hoy 6/12; EFE 7/12); 18 refugios en la zona sur |
| Tablada Nueva | 55% | no nombrado; sí «Bañado Norte» en general (9 refugios en la zona norte) |
| Tacumbú | 36% | nombrado; SEN: 18 familias evacuadas en el Bañado Sur de Tacumbú (Hoy 6/12) |
| Ricardo Brugada (Chacarita) | 19% | nombrado entre los más afectados (EFE 7/12); 2 refugios en la Chacarita |
| Las Mercedes | 12% | **no nombrado**: es la zona baja de los arroyos Las Mercedes y Perú detrás de la Costanera |
| Virgen de Fátima | 9% | no nombrado |
| Santa Rosa | 8% | nombrado (EFE 7/12) |
| Doctor Francia | 6% | no nombrado (Sajonia, vecino, sí; sin límite en OSM) |
| Itá Enramada / Jara / Zeballos Cué | 4% / 2% / 2% | no nombrados |
| Republicano / Itá Pytã Punta | 0% | no nombrados |
| La Catedral / Villa Morra | 0% | no nombrados |

Nombrados sin límite en OSM (no se pueden medir): Banco San Miguel, Bañado Tacumbú, Sajonia, San Cayetano, Puerto Botánico,
Jukyty, Azteca, Maracana'i, Ka'i Kygua, Villa Belén.

Rellenos como paso libre o como terraplén cerrado (6,08 m): solo cambia Ricardo Brugada (19% → 2%) y apenas Doctor Francia;
Las Mercedes sigue conectada por los arroyos. Como la Chacarita figura entre los barrios con evacuados, se mantiene el paso libre.

## Pendiente
- Sentinel-1 de las crecidas de 2019 (y 2015-16 si hay cobertura) como extensión observada.
- Cota: se usa 53,32 m (decidido el 11/12/2026). No se va a consultar a los autores del informe ni a la DMH/IGM/DISERGEMIL
  (decidido el 12/12/2026); si aparece una referencia oficial de «NMM» contra EGM2008, rehacer la conversión.
- Las Mercedes (zona baja de los arroyos Las Mercedes y Perú detrás de la Costanera): el mapa la pinta a 6,08 m y ningún
  reporte de diciembre de 2026 la nombra. Revisar si aparece información.

## Terreno decidido (14/12/2026): FABDEM, cero 53,32 m EGM2008
Se comparó con el agua vista por Sentinel-1 (12/12) y Sentinel-2 (13/12) en `experimentos/sentinel1_12dic/`: en zonas abiertas
FABDEM y GLO-30 empatan (~60%); donde difieren (vegetación) los satélites no ven el agua, así que no deciden.
**Licencia: FABDEM es CC BY-NC-SA 4.0 (no comercial). Si el mapa se usa en un trabajo comercial (pago, por encargo o con
publicidad), hay que pasar a GLO-30**: `python scripts/pipeline/build_mapa.py --dem glo30` (licencia de Copernicus, permite uso
comercial con atribución) y sacar web/data/LICENSE-terreno.md.

