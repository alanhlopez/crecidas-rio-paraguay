# Control de la planilla de la ANNP (14/12/2026)

`control.py` → `control.csv` y `data/raw/annp/calidad.csv` (filas dudosas: no se usan hasta revisarlas; el crudo no se toca).

1. **Estaciones de Paraguay contra la DMH**: 97,0% iguales al centímetro en filas normales y 96,9% en las leídas con
   `pdftotext -raw` (jul–sep 2025). Las diferencias son en su mayoría de un día (planilla corrida o corrección posterior).
2. **Brasil contra la ANA** (la ANNP lee a la mañana; la ANA es promedio diario):
   - Ladário y Porto Murtinho: coinciden (mediana 0 cm). Un error en Murtinho el 23/11/2026 (2,39 m; ANA 3,51 m).
   - Cáceres: en buena parte de 2025 la ANNP marca 5–10 cm menos que la ANA, de forma pareja (no es la hora de lectura:
     con el río bajando, la lectura de la mañana debería ser más alta). Puede ser otra regla; no se marca, pero no usar
     sin revisar. Un error de tipeo el 27/1/2026 (61,7 m).
   - **Coímbra: dudosa entera.** No coincide con la ANA (Forte Coimbra): +0,5 a +1,2 m en jun–jul 2025 y −0,5 m en
     ago 2025, con una diferencia que cambia de a poco. No es un error de lectura del PDF (pasa en filas normales y
     `[raw]`). No sirve todavía para el problema de escala de Bahía Negra.
3. **Contra Lumajava** (solo coinciden sep–dic 2026; las filas `[raw]` son de 2025 y no se pueden comparar): Antequera,
   Rosario, Ita Enramada, Isla Margarita, Encarnación, Coratei, Panchito López y Villa Florida 100% iguales. Villeta: un
   día distinto (4/12/2026), el error es de Lumajava (8,02 m; la ANNP 5,02 m es coherente con los días vecinos).
   Itá Pirú: un error de la ANNP (20/11/2026, 4,15 m; DMH y Lumajava 7,15 m). Ciudad del Este (mediana −20 cm) e Yguazú
   (−217 cm) no son comparables: otra hora de lectura con el Paraná regulado por Itaipú, y probablemente otra regla.
4. **Coherencia con la variación que publica la misma planilla**: las filas `[raw]` dan igual o mejor que las normales
   en todas las estaciones (85–100%; las más bajas son las del Paraná alto, también bajas en filas normales).
