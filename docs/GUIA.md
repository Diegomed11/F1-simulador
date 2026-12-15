# De la semilla a la pista

**Cómo demostrarlo en ocho segundos.** Abre [la carrera](http://127.0.0.1:3000/) con los [dos servidores encendidos](../README.md#arrancar-el-simulador). Elige **Iniciar carrera** a 64×. Si había una carrera pausada, usa la flecha circular **Repetir demo**. Deja seleccionado a Pérez (PER). Cuando veas su avería, pulsa **Ver cálculos**. El reloj se detiene. Elige la vuelta 4 del líder a la izquierda y el paso 6 de PER a la derecha. Pulsa el paso 5 para contrastar un coche que sigue operativo con uno que se retira.

![Tabla de Poisson, matriz de transición y sorteos de Pérez](../assets/vistas/calculos.png)

## Recorrido de Python para exponer

En Windows abre [Exponer.cmd](../Exponer.cmd) con doble clic o ejecuta el siguiente comando desde la raíz del clon. La primera vez, [prepara el entorno de Python](../README.md#arrancar-el-simulador) con los dos primeros comandos. La exposición de consola funciona sin levantar los servidores, sin Node.js y sin Blender.

```powershell
.\.venv\Scripts\python.exe backend\pitwall\exposicion.py
```

**Enter** avanza una pantalla y **Q** seguido de Enter termina el recorrido. La exposición usa la semilla 949531. Hay dos pausas adicionales para separar las probabilidades de la matriz y los cruces de la clasificación. En la consola interactiva aparecen los 20 riesgos y se amplía la matriz de Pérez. Con `--todo` o al redirigir la salida se imprimen las 20 matrices sin pausas.

### Qué enseñar en cada archivo

| Paso | Archivo y código para señalar | Qué explicar al ver la salida |
|---|---|---|
| 1 | [procesos.py](../backend/pitwall/procesos.py) · `CongruencialLineal.random` | Cada entero se divide entre 2³². El cuarto uniforme vale 0.854805738. Todavía no se ha decidido si hay un incidente. |
| 2 | [poisson.py](../backend/pitwall/poisson.py) · `INCIDENTES.sample(u)` | Compara U con F(k). En V1, V2 y V3 sale cero. En V4 sale uno y en V38 salen dos. La media teórica es 10.6 incidentes por carrera. Esta carrera tiene 7 en 6 vueltas. |
| 3 | [sorteos.py](../backend/pitwall/sorteos.py) · `abrir_vuelta` y `Seleccion.indice` | En V4 el sorteo de gravedad supera 0.75. El de selección da el índice 1, el segundo código al ordenar los 20 activos. Es ALO. Los dos sucesos de V38 son leves. |
| 4 | [fiabilidad.py](../backend/pitwall/fiabilidad.py) · `estimar_inscripciones` y `mostrar_matrices` | Primero enseña los fallos y las vueltas en riesgo. PER tuvo 0 fallos en 818 vueltas y el ajuste con su equipo le asigna un riesgo base positivo. Señala la diferencia entre riesgo base, riesgo de la demo y fiabilidad por vuelta. Después lee cada fila de la matriz. |
| 5 | [markov.py](../backend/pitwall/markov.py) · `registro["pasos"]` | La fila operativa de PER da el umbral 0.998286325. Compara U en V5 y V6. En V6 pasa a retirado, así que sólo completó 5 vueltas. Con ALO se ve cómo un choque interrumpe la cadena. |
| 6 | [ritmo_seco.py](../backend/pitwall/ritmo_seco.py) · `predecir` y `residuos_para` | Suma estimación y variación para cada sector. En V2 Leclerc tarda 85.626 s y acumula 173.805 s desde la salida. |
| 7 | [competicion.py](../backend/pitwall/competicion.py) · `disputar` | Lee los cruces en orden de reloj. NOR pasa primero por el sector 1 y LEC termina antes la primera vuelta. Al final se ordena por distancia y tiempo. NC indica que el coche quedó sin clasificación. |
| 8 | [api.py](../backend/pitwall/api.py) · `avisos` | Muestra un cruce real en milisegundos y los dos primeros avisos. Divide 258.392 y 445.371 segundos entre 64 para situarlos en la web. Ejecutar este archivo imprime la muestra. Para servir peticiones se usa Uvicorn. |

Las clases matemáticas `Poisson`, `Bernoulli` y `CadenaMarkov` viven en [procesos.py](../backend/pitwall/procesos.py). Los archivos de demostración utilizan esas mismas clases y los registros del motor. Cada archivo se puede ejecutar por separado. El recorrido completo comparte en memoria una carrera para consultar sus sorteos y tiempos.

### Ejecutar sólo una parte

En el editor selecciona el intérprete `.venv\Scripts\python.exe` del proyecto y pulsa **Ejecutar archivo de Python** en cualquiera de los ocho archivos. También puedes usar PowerShell desde la raíz.

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python backend\pitwall\procesos.py
& $python backend\pitwall\poisson.py
& $python backend\pitwall\sorteos.py
& $python backend\pitwall\fiabilidad.py
& $python backend\pitwall\fiabilidad.py --piloto PER
& $python backend\pitwall\markov.py --piloto PER
& $python backend\pitwall\markov.py --piloto ALO
& $python backend\pitwall\ritmo_seco.py
& $python backend\pitwall\competicion.py
& $python backend\pitwall\api.py
```

En `fiabilidad.py` sin argumentos se imprime primero la tabla completa y luego las 20 matrices. En una matriz, la primera columna significa operativo y la segunda significa retirado por avería. La segunda fila siempre vale [0, 1]. En `markov.py` el piloto predeterminado es PER. Se admite cualquier código de la parrilla en ambos archivos.

Para cerrar, abre la web con **Repetir demo** y, tras la avería, pulsa **Ver cálculos**. Busca la misma vuelta 4 del líder y el paso 6 de PER. Al elegir **Nueva carrera** cambia la semilla y los sorteos pueden ser distintos.

## Dónde está cada cosa

![Recorrido de la petición, los sorteos y la carrera](mapa.svg)

| Quiero… | Archivo | Qué buscar |
|---|---|---|
| Elegir la semilla de la presentación | [directo.tsx](../web/app/monza/directo.tsx) | `demostracion` fija la primera carrera y la repetición. **Nueva carrera** solicita otra semilla al terminar. |
| Seguir la petición | [Next.js](../web/app/api/%5Brecurso%5D/route.ts) y [FastAPI](../backend/pitwall/api.py) | `coches()` da la parrilla. `iniciar()` llama a `simular()` y devuelve la carrera completa. |
| Explicar las distribuciones | [procesos.py](../backend/pitwall/procesos.py) | `CongruencialLineal`, `Bernoulli`, `Poisson.tabla` y `CadenaMarkov.matriz`. |
| Ver qué uniforme corresponde a cada vuelta | [sorteos.py](../backend/pitwall/sorteos.py) | `Sorteos` reserva números. `abrir_vuelta` y `averia` registran lo observado. `informe` lo devuelve a la web. |
| Cambiar la frecuencia de sucesos | [sorteos.py](../backend/pitwall/sorteos.py) y [competicion.py](../backend/pitwall/competicion.py) | `INCIDENTES` es la tasa por vuelta, `GRAVEDAD` la probabilidad condicional y `FACTOR_AVERIAS` el multiplicador del riesgo mecánico. Reinicia Python después de editarlos. |
| Justificar el riesgo | [fiabilidad.py](../backend/pitwall/fiabilidad.py) y [participaciones.csv](../backend/pitwall/datos/fiabilidad_2024/participaciones.csv) | Fallos y exposición por piloto y equipo en las 15 primeras rondas de 2024. |
| Revisar tiempos y orden de llegada | [datos](../backend/pitwall/datos/), [ritmo_seco.py](../backend/pitwall/ritmo_seco.py), [trafico.py](../backend/pitwall/trafico.py), [parrilla.py](../backend/pitwall/parrilla.py) | Ritmo por sector, adelantamientos, cruces y clasificación por distancia y tiempo. |
| Entender el reloj | [competicion.py](../backend/pitwall/competicion.py) y [repeticion.tsx](../web/app/monza/repeticion.tsx) | `correr` procesa la próxima entrada de sector. La reproducción sincroniza coches, avisos y posiciones en milisegundos. |
| Modificar las tablas | [calculos.tsx](../web/app/monza/calculos.tsx) y [calculos.css](../web/app/monza/calculos.css) | Filtran por tiempo y resaltan el resultado. La interfaz usa los sorteos de Python sin volver a sortear. |
| Localizar las cámaras y los coches | [escena-monza.ts](../web/app/monza/escena-monza.ts), [camaras-pista.ts](../web/app/monza/camaras-pista.ts), [trayectorias.ts](../web/app/monza/trayectorias.ts), [modelos](../web/public/models/) y [Blender](../assets/blender/) | La TV y el circuito comparten tiempos. Los modelos ya están exportados para la web. |
| Ver las comprobaciones | [Python](../backend/tests/) y [navegador](../web/tests/) | Ejecuta los [comandos de prueba](../README.md#verificar-la-conexión-de-extremo-a-extremo). |

## 1. Qué procede de la práctica

En la carpeta de clase `Simulacion/Simulacion` se tomaron tres ideas concretas. Los originales se quedan fuera del repositorio y la otra PC no necesita tenerlos.

| Original del profesor | Adaptación en el simulador |
|---|---|
| `generators/LinearCongruentialGenerator.py` | Mismos parámetros y actualización de estado entero en `next_int()`. |
| `generators/Random.py` | Mismo cociente en `random()`. Como sólo se usa un generador, se integró en la misma clase. |
| `random_variables/bernoulli.py` | Misma regla de inversión. Ahora `sample(u)` recibe el número ya reservado para que la clase y la tabla puedan mostrar el mismo resultado. |

Los dos archivos de clase llamados `poisson.py` estaban vacíos. La tabla de Poisson, la cadena de Markov y el registro de la carrera son implementaciones del proyecto. Se omitieron otras distribuciones y menús de la práctica. En la PC de origen se compararon los primeros 10 000 uniformes y 10 000 resultados Bernoulli con p = 0.25, reiniciando cada prueba con 949531. Coincidieron todos.

### Cálculo a mano

```text
X₀ = 949531
Xₙ₊₁ = (1664525 × Xₙ + 1013904223) mod 4294967296
Uₙ₊₁ = Xₙ₊₁ / 4294967296
X₁ = 984027070   →   U₁ ≈ 0.229112
```

El módulo deja un entero entre 0 y 4294967295. Dividir por 2³² da un número en [0, 1). La semilla determina toda la secuencia. El generador es pseudoaleatorio y sirve para repetir el experimento. La coincidencia con la práctica verifica el código, sin demostrar independencia estadística.

| Índice, contando desde 1 | Uso |
|---|---|
| 1 a 53 | Un uniforme de Poisson por cada posible vuelta del líder. |
| 54 a 1113 | Una reserva por piloto y vuelta propia. Índice = 53 + 20 × (vuelta − 1) + cajón. |
| Desde 1114 | Dos números por incidente, para gravedad y objetivo. Después se reservan residuos de tiempos, duelos, servicio y causa de avería. |

Así, un retiro temprano no cambia el número mecánico asignado a otro piloto. Los números reservados después de un retiro no cuentan como transiciones observadas.

## 2. Poisson cuenta incidentes en la pista

Se modelan los incrementos del proceso en intervalos de **una vuelta del líder**. Se supone tasa constante e incrementos independientes. Para v vueltas, la media del conteo es 0.20 × v. En 53 vueltas se esperan 10.6 incidentes, que pueden ser leves o graves. El 0.20 es una tasa de demostración. La probabilidad de al menos uno en una vuelta es 1 − exp(−0.20) ≈ 18.13 %.

La tabla parte de P(0) = exp(−λ). Para k ≥ 1 calcula P(k) = P(k−1) × λ / k y acumula F(k) = P(0) + … + P(k). Elige el primer k con U < F(k). Los límites inferiores se incluyen y los superiores se excluyen.

| k | P(k) | F(k) | Intervalo aproximado |
|---:|---:|---:|---|
| 0 | 0.818731 | 0.818731 | [0, 0.818731) |
| **1** | **0.163746** | **0.982477** | **[0.818731, 0.982477)** |
| 2 | 0.016375 | 0.998852 | [0.982477, 0.998852) |
| 3 | 0.001092 | 0.999943 | [0.998852, 0.999943) |

La web incluye las demás filas hasta cubrir el mayor uniforme de 32 bits. Los cálculos usan la precisión completa. **Vueltas observadas** cuenta cuántas vueltas dieron exactamente k incidentes.

**Vuelta 4.** U₄ = 3671362687 / 4294967296 ≈ 0.854806. Cae en la fila 1. Para ese único incidente, Bernoulli con p = 0.25 da grave si U ≥ 0.75. Sale 0.804856, por lo que hay choque. Otro uniforme elige a ALO entre los coches disponibles ordenados por código. El aviso aparece a 258.392 segundos simulados, unos 4.04 segundos a 64×. Si hay varios impactos en la vuelta se eligen sin reemplazo.

## 3. Markov describe el estado mecánico de cada coche

Cada piloto tiene su propia cadena. Al iniciar **su vuelta**, el estado siguiente depende del actual y de un riesgo p constante para ese piloto. Filas = estado actual. Columnas = estado siguiente.

| De / a | Operativo | Retirado por avería |
|---|---:|---:|
| Operativo | 1 − p | p |
| Retirado por avería | 0 | 1 |

Cada fila suma 1. Retirado es absorbente. El simulador deja de generar observaciones al retirarse. Un accidente interrumpe la cadena antes del próximo sorteo mecánico y se cuenta por separado.

El riesgo combina las averías f del piloto en n vueltas expuestas con la referencia de su equipo. El peso k es la mediana de las exposiciones positivas por inscripción. Al estimar la referencia del equipo se excluye al propio piloto y se incorpora el resto de la parrilla. Se usa p base = (f + k × p equipo) / (n + k). Para que se aprecie en clase, p = mínimo(1, 4 × p base). El multiplicador y la tasa de incidentes son decisiones de la demo. Los resultados no son predicciones del Gran Premio.

**Pérez, cajón 8.** p ≈ 0.001713675. Si U < 0.998286325 sigue operativo. En caso contrario se retira.

| Vuelta propia | Índice U | U aproximado | Destino |
|---:|---:|---:|---|
| 1 | 61 | 0.794190 | Operativo |
| 2 | 81 | 0.657763 | Operativo |
| 3 | 101 | 0.133715 | Operativo |
| 4 | 121 | 0.402371 | Operativo |
| 5 | 141 | 0.661317 | Operativo |
| **6** | **161** | **0.999974** | **Retirado** |

U₁₆₁ = 4294855134 / 4294967296 supera el umbral a los 445.371 segundos simulados, unos 6.96 segundos a 64×. Sin choques, la probabilidad teórica de seguir operativo tras seis pasos era (1 − p)⁶ ≈ 98.9762 %. Se eligió esta semilla porque muestra un caso poco frecuente en pocos segundos. Para estimar frecuencias hay que comparar muchas semillas sin seleccionar sólo las interesantes.

## 4. Comprobarlo sin animación

Desde la raíz, con FastAPI en marcha, PowerShell puede pedir la misma carrera y comprobar las tablas incluso si la otra PC no tiene aceleración gráfica.

```powershell
$carrera = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/iniciar-monza -ContentType application/json -Body '{"semilla":949531}'
$carrera.poisson | Format-Table k, @{Label='P(k)';Expression={$_.probabilidad.ToString('G10')}}, @{Label='F(k)';Expression={$_.hasta.ToString('F10')}}
$carrera.ambiente[3] | Format-List
$carrera.markov.PER.matriz | ForEach-Object { $_ -join '   ' }
$carrera.markov.PER.pasos | Format-Table vuelta, @{Label='U';Expression={$_.u.ToString('F9')}}, origen, destino
$carrera.avisos | Select-Object -First 2
```

En las columnas de estado, 0 significa operativo y 1 significa retirado por avería. La API entrega toda la simulación de una vez. La interfaz oculta las vueltas futuras según el reloj. Cambiar la velocidad o la cámara sólo modifica la reproducción.
