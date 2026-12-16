# Proyección por ciudad (Concepción, Vallemí, Alberdi, Pilar) — regla fijada el 16/12/2026, ANTES de correr la prueba

**Ya hubo una prueba rápida previa** (anterior a esta regla, sin este diseño). Esta regla se escribe sabiéndolo y no se cambia
mirando los resultados. No hay "casi pasa". Nada de esto se publica sin OK de Alan; tampoco reemplaza nada de Asunción.

## Modelo
- LightGBM, un modelo por plazo (3, 7 y 15 días), mismos parámetros que el v2 de Asunción; predice el cambio de nivel de la ciudad.
- **Entradas:**
  - el nivel de la propia ciudad (mismas variables que el v2: nivel, cambios a 1–90 días, desvíos de medias, variabilidad,
    aceleración, época del año);
  - las estaciones de aguas arriba: las 9 de la ANA (Brasil), Fuerte Olimpo (DMH) y, según la ciudad, Vallemí y Concepción;
  - en **Alberdi y Pilar, también Asunción y Corrientes** (Paraná). Pilar suma Alberdi.
- **Atrasos:** cada estación entra con su atraso real (días entre su último dato y el de la ciudad, medido el 16/12/2026), el
  mismo al entrenar y al predecir. **Nunca vacías:**
  - una estación con más de 5 días de atraso o con variables vacías ese día se excluye, en el entrenamiento y en la predicción;
  - si queda alguna variable vacía, no se emite.
- **Datos:**
  - historia de la DMH más el dato diario;
  - fuera, los tramos dudosos: Concepción 1962 y Vallemí del 13/2 al 9/9/2011;
  - Bahía Negra no entra, por su cambio de escala desde 2021.

## Prueba
- Backtest por bloques de 5 años desde 1980 (Alberdi, desde 1995, porque su serie empieza en 1988). Cada bloque se entrena solo
  con fechas cuyo objetivo es anterior al bloque.
- **Corte de la regla:** al emitir, el río sobre el P90 de la ciudad (umbral de la DMH, informe del 1/12/2026) y subiendo más de
  0,5 m en 10 días.
- **Métrica:** error medio absoluto (MAE), modelo contra persistencia ("suponer que queda igual").
- **Intervalo:** del 95% de la diferencia MAE(modelo) − MAE(persistencia), por bootstrap de años (10.000 remuestreos, semilla
  fija).

## Se muestra un plazo de una ciudad solo si
- en ese corte el MAE del modelo es menor que el de la persistencia, **y**
- el intervalo del 95% por años de la diferencia no toca el cero (queda entero por debajo).
- Si no cumple, ese plazo no se muestra para esa ciudad.

## Rangos
- Cuantiles 5–95 (amplio) y 20–80 (central) de los errores fuera de muestra del backtest, por situación al emitir (subida:
  d10 > 0,5 m; resto).
- **Cobertura informada:** calibrados con los bloques anteriores a 2010 y medidos en 2010–2026. Se informa tal como salga.

## Notas del 16/12/2026, tarde (decisiones de Alan, después de ver la primera corrida)
- **Fuerte Olimpo, fuera del 9/2 al 9/9/2011 como entrada.** Motivo: en ese tramo la historia de la DMH queda hasta 2,3 m por
  debajo de la ANA mientras las estaciones vecinas suben, y el 10/9 salta al valor de la ANA. Es el mismo problema que el de
  Vallemí, que ya estaba excluido. Se vuelve a correr la prueba y se informa si cambia algo; los criterios no cambian.
- **Plazos escalonados:** un plazo se muestra solo si pasan también los más cortos. Si una ciudad queda con menos plazos, la página
  dice: "A más plazo todavía no tenemos una proyección confiable para esta ciudad".
- **Rangos de 15 días más anchos**, para cubrir cerca del 90% en años que no se usaron para calibrarlos:
  - el nivel de cola se elige calibrando con los años anteriores a 2005 y midiendo en 2005–2009, y es el más angosto que cubre
    al menos 90%;
  - la cobertura que se informa es la de 2010–2026, que no intervino en la elección;
  - 3 y 7 días siguen con 5–95.
- **Cobertura mínima** (agregado el 16/12/2026 por la noche, **después de ver los resultados**): un plazo se muestra solo si, además
  de pasar la regla, el rango amplio cubrió al menos 8 de cada 10 casos en subidas en 2010–2026. Es escalonado como lo anterior.
  Este criterio **solo quita plazos**, nunca agrega. Con él, Alberdi queda a 3 y 7 días: a 15 días cubrió 74%. Las emisiones ya
  guardadas no se tocan.
