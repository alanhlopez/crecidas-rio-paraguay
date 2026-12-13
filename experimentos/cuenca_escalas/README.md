# ¿Cambió la escala de alguna regla? (13/12/2026)

Prueba: diferencia mediana anual de cada estación de la grilla de Cuenca contra una o dos vecinas (`saltos.py`), y para los
casos sospechosos, nivel de la estación **a igual nivel de la vecina** antes y después del posible salto (un año húmedo o
seco mueve la diferencia anual, pero no el nivel a igual nivel de la vecina).

| Estación | Resultado | Qué se hizo |
|---|---|---|
| **Bahía Negra** (67005000) | Desde 2021 marca ~1,7–2 m más que antes **para el mismo nivel en Porto Esperança** (p. ej., con Porto Esperança en ~1 m: 1,50 m en 2010–19, 3,18 m en 2021–26). Empieza en la serie de la ANA, antes del pase a la DMH. Murtinho − Esperança no cambia (salto propio de Bahía Negra). Con Porto Esperança en ~3 m hay solo 32 días en 2021–26 y ahí la diferencia no se ve: puede ser un cambio de control en aguas bajas y medias más que de cero. | Sin percentil ni franja en Cuenca |
| **Fuerte Olimpo** (67024000) | Contra Porto Murtinho, la diferencia anual subió de ~0,5 a ~0,9 m desde 2021, pero a igual nivel de Murtinho el cambio es irregular (+0,1 a +0,95 m, y −0,6 m con Murtinho en 6 m durante esta crecida). **Evidencia débil.** | Nada: se marcó el 13/12 y se sacó el mismo día por evidencia débil |
| **Paso de Patria** (2000086258) | Desde mediados de 2022 marca ~1,3–1,5 m más que antes para el mismo nivel en Corrientes, en todos los niveles. Itá Corá − Corrientes no cambia. Serie de solo 7 años. | Sin percentil ni franja en Cuenca |
| Pilar (67900000) | Al pasar de la ANA a la DMH (18/5/2024) marca más en aguas bajas (+0,85 m con Alberdi en ~1 m), igual con Alberdi en 3–4 m. Cambio de control en aguas bajas, no de cero. Hoy está alto: el percentil no se ve afectado. | Nada |
| Vallemí, Concepción | Diferencias que derivan de a poco desde 2014–2017; no hay un escalón en el pase ANA → DMH (diferencia antes/después del 18/5/2024: 0,01 → −0,02 m y −0,71 → −0,73 m). | Nada |
| Cáceres | Contra Barra do Bugres baja de a poco de 1,5 a 0,7 m (1998–2013); contra Porto Conceição, estable desde 2006. Cambio gradual (cauce), no un salto. | Nada |
| Miranda, Coxim, São Jerônimo | Ríos distintos de sus vecinas: la diferencia anual varía ±1–2 m por las lluvias de cada cuenca y no permite detectar un salto. **Sin prueba posible con estos datos.** | Nada |
| Humaitá, Itá Corá, Ayolas | Series de 7–11 años: muy cortas para separar un salto de la variación entre años. | Nada |

```
.venv/bin/python experimentos/cuenca_escalas/saltos.py experimentos/cuenca_escalas/resultados
```
