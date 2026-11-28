# Llevant Refrigerats · Planificación de la producción con MILP

Modelo de programación lineal entera mixta (MILP) en Pyomo para planificar una semana de producción de bebidas lácteas, con validación independiente de la solución y dos experimentos de sensibilidad.

## El problema

Llevant Refrigerats tiene que planificar de lunes a viernes la compra de leche cruda, su procesado y tratamiento térmico, la fabricación de tres bebidas (Origen, Pro y Fruta), el almacenamiento en cámara y la venta en dos canales. El objetivo es maximizar el beneficio semanal respetando capacidades de recepción, líneas, cámara, recetas y demanda.

## El modelo

Decide, para cada día, cuánta leche comprar y cuántos camiones usar, cuánto procesar y tratar, qué bebidas fabricar y en qué cantidad, cuánto almacenar y cuánto vender en cada canal. Tamaño: **434 variables** (395 continuas, 10 enteras, 29 binarias) y **574 restricciones**.

Sobre el modelo base se añaden cuatro ampliaciones:

- **A1 · Demanda diferida:** parte de la demanda se puede servir otro día, con penalización.
- **A2 · Turno extraordinario:** la línea de elaboración puede ampliar horas con turnos extra.
- **A3 · Vida útil de los componentes:** los componentes lácteos caducan si no se usan a tiempo.
- **A4 · Mantenimiento del tratamiento térmico:** linealizado con variables por programa y una cota big-M.

La función `validar()` recalcula todas las condiciones del enunciado por un camino independiente del modelo (simulación de lotes, acumulados y beneficio término a término), con tolerancia 1e-4.

## Resultados

**Caso base:** beneficio óptimo de **61.905,36 €**, con toda la demanda servida (71.800 kg).

**Experimento 1 · Demanda de ×0,90 a ×1,33.** La planta atiende hasta un +32 % de demanda; a +33 % no hay solución factible. El límite lo marcan la cámara y el máximo de bebidas distintas por día, no las horas de producción.

**Experimento 2 · Aplazamiento × turnos (diseño 3×3).** Poder aplazar demanda vale unos 2.900 €/semana y los turnos extraordinarios unos 2.400 €/semana. Basta con uno de los dos acuerdos para que el plan sea factible; sin ninguno, no lo es. El segundo turno no aporta nada.

![Uso de recursos en el caso base](figuras/base_recursos.png)

![Experimento 2: aplazamiento × turnos](figuras/exp2.png)

## Cómo ejecutarlo

```bash
pip install -r requirements.txt
python modelo.py
```

Por defecto usa Gurobi (necesita `gurobipy` y licencia). Si no tienes licencia, usa HiGHS, que se instala con `requirements.txt`:

```bash
SOLVER=appsi_highs python modelo.py
```

El script resuelve el caso base, muestra y valida la solución, ejecuta los dos experimentos, guarda las figuras en `figuras/` y los resultados de los experimentos en `resultados_Exp1.csv` y `resultados_Exp2.csv`.

## Estructura

```
├── README.md
├── requirements.txt
├── modelo.py          # modelo, resolución, validación, experimentos y figuras
├── data/              # datos en .tab (caso base)
│   ├── Exp1/          # escenarios del experimento 1
│   └── Exp2/          # escenarios del experimento 2
├── figuras/           # figuras generadas por modelo.py
└── docs/memoria.pdf   # memoria del trabajo
```

## Autores

Pablo Lucas Mora, Joaquín Serena Morales y Miguel Gil Jiménez.

Trabajo académico (TR1) de la asignatura Métodos Cuantitativos de Organización Industrial, Universitat Politècnica de València (UPV).

Se ha usado IA como complemento y ayuda para escribir parte del código, la documentación y la preparación del repositorio. El planteamiento del modelo, las decisiones y el desarrollo del trabajo son de los autores.
