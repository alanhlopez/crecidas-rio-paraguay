# Corrientes: ¿por qué la serie reconstruida quedó baja? (diciembre de 2026)

Contexto: desde el 18/5/2024 (fin de la serie ANA 68100000) el dashboard usa una Corrientes reconstruida con una regresión
sobre Itá Corá (día anterior) y Humaitá (`scripts/pipeline/corrientes.py`). En diciembre de 2026 quedaba ~40 cm por debajo
del nivel que publica Lumajava.

## 1. ¿Cambio de escala en Lumajava el 30/11? No.
La diferencia Lumajava − reconstrucción ya era de +43 cm (mediana) entre el 15/09 y el 29/11, y +38 cm desde el 30/11.
El 30/11 de Lumajava (6,27 m) es un dato suelto que no cierra con su propia variación (marcado `salto`).

## 2. ¿La regresión fuera de su rango? Tampoco alcanza.
`desvio_nivel.py` → `resultados/desvio_vs_nivel.png`, `resultados/pendientes.csv`.
La diferencia de 2026 **baja** con el nivel (−9 cm por metro de Corrientes, r = −0,53) en vez de crecer, y queda 30–60 cm por
encima del residuo histórico de la misma regresión a niveles iguales (2019–2024 con 4,5–6,7 m: residuo ~+2 a +15 cm).

## 3. Serie oficial: Prefectura Naval Argentina vía INA (alerta.ina.gob.ar, API pública "a5")
Estación 19 "Corrientes" (escala PNA, `cero_ign` 42,39 m), serie 19 de altura hidrométrica, 1901 a la fecha.
Pedido único: `https://alerta.ina.gob.ar/a5/obs/puntual/series/19/observaciones?timestart=2015-01-01&timeend=2026-12-12`
(6421 lecturas; promedio por día en hora de Paraguay).

| Comparación | Días | Resultado |
|---|---|---|
| PNA (INA) − ANA 68100000, 2015 → 17/5/2024 | 3185 | mediana **0 cm** en cada año (media entre −0,6 y +0,2 cm) → **mismo cero** |
| Lumajava − PNA (INA), 15/09 → 11/12/2026 | 57 | mediana 0 cm; el 30/11 marcado `salto` da +20 |
| PNA (INA) − reconstrucción, por trimestre desde 18/5/2024 | 828 | de **−46 cm** (2025 T2) a **+53 cm** (2026 T2) |

Conclusión: la serie ANA y la de Prefectura son la misma escala, así que el percentil contra la serie ANA es válido **si el
nivel actual sale de la Prefectura** (o de Lumajava, que la copia). El problema es la reconstrucción: desde mayo de 2024
erró en ambos sentidos por decenas de centímetros, no solo ahora. El "error medio 14,6 cm" de su validación (2023–24) no
se sostuvo fuera de ese período.

## 4. Qué se cambió (11/12/2026)
- `scripts/pipeline/descargar_ina.py`: Corrientes y otras 9 escalas de Prefectura desde el INA (historia una vez; después una
  consulta por día desde las 14:00, con revisión de 7 días). Licencia: el Sistema de Alerta no publica condiciones de uso
  propias; el portal del INA (argentina.gob.ar) licencia sus contenidos bajo CC BY 4.0 "excepto cuando se declare lo
  contrario", sin decir si alcanza a los datos de alerta.ina.gob.ar. Se cita "INA – Sistema de Alerta (escala de Prefectura
  Naval Argentina)".
- `scripts/pipeline/corrientes.py`: ANA hasta el 17/5/2024 + INA desde el 18/5/2024; la regresión solo rellena días pasados
  sin dato del INA (14 días, 29/6–12/7/2024).
- Lo que cambió en la página (11/12/2026): nivel de Corrientes 5,67 → 6,07 m; promedio de 14 días 5,70 → 6,16 m;
  percentil 93 → 98; puesto entre los años 9.º → 4.º de 121 (más altos: 1982, 2015, 1997); la frase `cuenca-parana`
  sigue siendo cierta.
- Historia: los 2.090 días que le faltan a la ANA hasta el 17/5/2024 se completan con el INA (fuente 'ina' en
  68100000_Corrientes_extendida.csv): 2008–2012 casi enteros (incluye la crecida de 2009–10), más días sueltos de 2002,
  2007, 2013–2016, 2019–2024. Nivel medio de esos días 3,80 m contra 3,43 m de la ANA: la historia estaba sesgada hacia
  abajo. Para la ventana 28/11–11/12: 125 años en vez de 121, p90 4,88 m en vez de 4,75; percentil (98) y puesto (4.º)
  no cambian (2009 da 5,60 m, el más alto de los agregados).
- Puesto: se ordena el promedio de los 14 días que terminan en el último dato (28/11–11/12) contra el promedio de las
  mismas fechas de cada año anterior con algún dato en esa ventana (los 125 años tienen los 14 días). No es el máximo
  anual ni el nivel de un solo día. No se muestra en la página.

## 5. Pendiente (no tocar el modelo hasta repetirlas)
- **Prueba del remanso** (`scripts/modelo/proy_corto_v3.py`, `data/processed/bt_v3.csv`): leyó Corrientes de
  `data/raw/estaciones/68100000_Corrientes.csv` (ANA, termina el 17/5/2024), no de la reconstrucción. Para 2024–2026 no
  tuvo Corrientes (faltante). Repetirla con la serie ANA + INA.
- **Pico de temporada** (`experimentos/lluvia/pico_temporada.py`): no usa Corrientes; no hay nada que repetir por esto.
- Si en algún análisis fuera del repo se usó `68100000_Corrientes_extendida.csv` para 2024–2026, ese tramo era la
  reconstrucción (error medio 31 cm).
