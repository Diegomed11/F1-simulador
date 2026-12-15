# F1 simulador

Proyecto de **Simulación Básica** de [Diegomed11](https://github.com/Diegomed11). En Monza, 20 coches disputan 53 vueltas en seco. La pregunta para clase es **¿cómo cambia una carrera cuando el azar determina los incidentes en pista y las averías de cada coche?**

[Abrir simulador local](http://127.0.0.1:3000/) · [Video de 15 segundos](assets/vistas/monza-en-directo.mp4) · [Parrilla en TV](assets/vistas/parrilla-tv.png) · [Circuito completo](assets/vistas/parque-monza.png) · [Captura de la carrera](assets/vistas/directo-monza.png) · [Cambiar de PC](#cómo-cambiar-de-pc-sin-perder-el-punto-de-trabajo)

[Diagrama del proyecto](docs/mapa.svg) · [Guía de la demostración y ejercicios resueltos](docs/GUIA.md) · [Captura de las tablas](assets/vistas/calculos.png)

## Relevo vigente entre PCs

**15 de diciembre de 2026 · Recorrido de consola para la exposición.** Abre [Exponer.cmd](Exponer.cmd) en Windows o ejecuta `.\.venv\Scripts\python.exe backend\pitwall\exposicion.py` desde la raíz. Pulsa **Enter** para avanzar y **Q** seguido de Enter para salir. [Guion de los ocho archivos, resultados y comandos](docs/GUIA.md#recorrido-de-python-para-exponer).

- **Consola.** [exposicion.py](backend/pitwall/exposicion.py) coordina los pasos. [poisson.py](backend/pitwall/poisson.py) muestra los intervalos y los incidentes, [fiabilidad.py](backend/pitwall/fiabilidad.py) imprime las probabilidades de los 20 participantes y sus matrices, y [markov.py](backend/pitwall/markov.py) permite seguir a un piloto. La presentación guiada destaca la matriz de PER. Añade `--todo` a la ejecución de Python para imprimirlas todas sin pausas.
- **Motor.** [procesos.py](backend/pitwall/procesos.py) contiene el generador del profesor y las distribuciones. [sorteos.py](backend/pitwall/sorteos.py) conserva los candidatos en cada choque. [ritmo_seco.py](backend/pitwall/ritmo_seco.py), [competicion.py](backend/pitwall/competicion.py) y [api.py](backend/pitwall/api.py) muestran sectores, clasificación y una muestra de la respuesta que recibe la web.
- **Pruebas.** Pasaron las 24 pruebas de `.\.venv\Scripts\python.exe -m unittest discover -s backend/tests`, incluidas seis de [consola](backend/tests/test_exposicion.py). Se probó el lanzador de Windows en terminal interactiva y se comparó la respuesta completa del motor antes y después para las semillas 949531, 0, 8 y 42. Los resultados coincidieron. El frontend se conserva sin cambios.
- **Pendiente.** Ensayar el tamaño de letra en el proyector. La escena animada nativa de Blender conserva la versión anterior. La exposición de consola y la web funcionan sin regenerarla. Sin bloqueos conocidos.
- **Primer paso en la otra PC.** [Actualizar el clon](#cómo-cambiar-de-pc-sin-perder-el-punto-de-trabajo), preparar el entorno con los dos primeros comandos de [arranque](#arrancar-el-simulador) y abrir `Exponer.cmd`. La consola no requiere servidores. Para la parte visual, arrancar FastAPI y Next.js y elegir **Repetir demo**. Los guardados son locales a cada navegador.

## Guion para la demostración

1. Pulsa **Iniciar carrera** a 64× con PER seleccionado. Si hay una carrera previa, usa **Repetir demo** en pausa. La semilla 949531 permite repetir el ejemplo.
2. Hacia el segundo 4 ocurre el choque de Alonso. Hacia el 7 Pérez se retira por avería. Pulsa **Ver cálculos** cuando aparezca el segundo aviso.
3. Elige la vuelta 4 del líder. La tabla de Poisson usa U ≈ 0.854806 y da un incidente. Bernoulli determina que es grave. En la matriz de Pérez compara sus pasos 5 y 6. U ≈ 0.999974 supera el umbral de permanencia de 0.998286 y pasa al estado absorbente.
4. Cierra el panel y pulsa **Continuar carrera**. Al finalizar, **Nueva carrera** genera otra semilla. El guion elegido sirve para enseñar los procesos. Para estudiar su frecuencia hay que usar muchas carreras sin seleccionar el resultado.

![Flujo de la simulación](docs/mapa.svg)

## Arrancar el simulador

Entorno comprobado en Windows con Python 3.14, Node.js 24 y npm 11. Desde la raíz del clon, instalar las dependencias la primera vez en esa PC. Si ya existe `.venv`, comenzar en el segundo comando para instalar las dependencias del motor.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
npm.cmd --prefix web ci
```

Abrir dos terminales en la raíz del repositorio y mantener ambas en marcha. En la primera, iniciar el motor HTTP.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.pitwall.api:app --host 127.0.0.1 --port 8000
```

En la segunda, iniciar la interfaz.

```powershell
npm.cmd --prefix web run dev -- --hostname 127.0.0.1 --port 3000
```

Abre [Monza](http://127.0.0.1:3000/). La vista inicial es la cámara de pista. Puedes pausar, reanudar, elegir 1×, 16× o 64× y pulsar **Ver circuito** para abrir la vista aérea de Monza. **Cámara de pista** vuelve a la transmisión. Si la carga de la TV tarda más de seis segundos después de tener el mapa disponible, se puede arrancar en la vista aérea y cambiar a la TV al completarse la descarga. Sin WebGL se usa el mapa ligero. Toca un coche o elige su fila para ver su estado y riesgo. En móvil, desliza la clasificación en horizontal. El icono de las cuatro esquinas amplía la imagen en ambas vistas. La configuración de movimiento reducido del sistema desactiva las animaciones de la interfaz. Usa la rueda o una pinza para acercarte y arrastra para mover el mapa. El botón de centrar recupera el circuito completo.

La portada consulta `GET /api/coches-monza` y llama a `POST /api/iniciar-monza` con la semilla inicial o guardada. Para una carrera nueva envía un objeto vacío. Python devuelve los cruces, incidentes y averías. El reloj del navegador sincroniza las posiciones y los contadores.

La [documentación interactiva de FastAPI](http://127.0.0.1:8000/docs) muestra los esquemas y permite enviar peticiones. El navegador llama a Next.js en su propio origen. Next.js reenvía la petición a Python. Si se cambia el puerto del motor, definir `PITWALL_API_URL` en la terminal de Next.js antes de iniciarlo.

### Verificar la conexión de extremo a extremo

Desde la raíz, con las dependencias instaladas, ejecutar:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v
cd web
npx.cmd playwright install chromium
npm.cmd run build
npm.cmd run test:e2e
```

Playwright levanta servidores de prueba en 8103 y 3103. Deja libres esos puertos. Las pruebas cubren límites de la tabla, momentos muestrales, matriz y estados, trazas, clasificación, controles, recuperación y modos de cámara. La [guía](docs/GUIA.md) también explica cómo consultar directamente la respuesta de Python.

## Datos y alcance

La carrera usa los [parciales de Monza 2024](backend/pitwall/datos/monza_2024_vueltas.csv) y el [informe de cobertura](backend/pitwall/datos/cobertura_monza_2024.md). Los incidentes se sortean por vuelta del líder con λ = 0.20. Cada uno tiene una probabilidad de gravedad del 25 %. El riesgo mecánico por vuelta de cada coche se multiplica por cuatro para la exposición, con límite de 1. Son parámetros de la demostración.

El laboratorio de estrategias, el experimento Monte Carlo de las vueltas 18 y 20, el grafo RDF y los cambios meteorológicos se retiraron del código activo. El [archivo previo a la limpieza](https://github.com/Diegomed11/F1-simulador/tree/667c45776bcabd216013b8c783e4a72c7fcaa284) conserva esos materiales. Los enlaces antiguos de la web conducen a la carrera.

**Calibración previa al GP de Italia de 2024.** Se usaron sólo las carreras principales de la temporada 2024, rondas 1–15, desde Baréin hasta Países Bajos. Las dos tablas se regeneran desde la raíz con `uv run --script backend/pitwall/datos/fiabilidad_f1db.py`. El importador lee los `race-results.yml` de una revisión fija. Los CSV se pueden usar sin conexión. Para las tablas derivadas de F1DB se seleccionaron carreras, se clasificaron causas y se calcularon estimaciones. [Fuente y revisión](https://github.com/f1db/f1db/tree/39e0fdecb216a5104e3ebaa58ad51acb57509784/src/data/seasons/2024/races) · [Licencia de F1DB, CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

### Escena de Blender y modelos para la web

La línea central y la entrada y salida de pits proceden de la sesión 9590 de OpenF1. Para las cámaras a pie de pista, la ortofoto AGEA del vuelo de 2024 se recortó y registró con la pista. Se conserva el ajuste afín en el repositorio. El mosaico abarca 3584 × 4096 píxeles, aproximadamente 0.84 m por píxel en este registro. Al acercarse se cargan 17 parcelas de 1024 × 1024, aproximadamente 0.42 m por píxel. El parque incorpora el relieve estimado de las copas, seis cubiertas levantadas sobre sus huellas y el cruce a dos niveles del Serraglio con el óvalo histórico. El podio, la altura de los edificios, los pórticos, las gradas y la asignación de los garajes se modelaron como aproximaciones. La referencia de Imola orientó el estilo del diorama. [Servicio AGEA](https://geoportale.agea.gov.it/image/rest/services/AgEA/Ortofoto_AgEA_2024/ImageServer/WMTS) · [Ortofoto © AGEA, CC BY 4.0](https://geoportale.agea.gov.it/legal-notes) · [Registro del mosaico](web/public/models/parque/registro.json) · [Historia del circuito y el paso del Serraglio](https://www.monzanet.it/en/history/) · [Referencia visual de Imola](https://sketchfab.com/3d-models/cartoon-race-track-imola-006fbf1b20b140c7b08883335d197f99)

El asfalto de carrera, el de boxes, la grava y el césped usan mapas de color, normales y rugosidad. La fibra de carbono tiene su propia trama y los neumáticos conservan el aro de compuesto. Se hornearon doce vistas de dos árboles escaneados para representar el bosque y se distribuyeron espectadores en las tribunas con niveles de detalle. Un cielo HDR proporciona la iluminación. Los materiales escaneados y el cielo se distribuyen bajo CC0. [Asfalto](https://polyhaven.com/a/asphalt_track) · [Pit lane](https://polyhaven.com/a/asphalt_pit_lane) · [Hierba](https://polyhaven.com/a/grass_ground) · [Grava](https://polyhaven.com/a/gravel_floor) · [Árbol de copa](https://polyhaven.com/a/tree_small_02) · [Árbol de parque](https://polyhaven.com/a/island_tree_02) · [Cielo de seco](https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky) · [Licencia de Poly Haven](https://polyhaven.com/license)

El reloj deportivo gobierna el movimiento. Los coches frenan y aceleran dentro de cada sector con las 161 muestras normalizadas del perfil de Leclerc en V1 y V30, respetando los parciales propios de cada piloto. La dirección mueve las ruedas delanteras, las manos y el volante. El chasis cabecea al frenar y se inclina en curva. Un accidente tiene un desplazamiento lateral temporal y la avería termina el registro del coche. En boxes, el gato levanta el coche, se retiran las cuatro ruedas y salen las del nuevo compuesto. La torre muestra el paso por pits y el resultado de los abandonados al cierre. [Telemetría OpenF1](https://openf1.org/docs/#car-data) · [Servicio en boxes](assets/vistas/servicio-monza.png) · [Vista aérea de los boxes](assets/vistas/boxes-aereos.png)

El mapa sitúa los coches sobre la ortofoto de Monza de 2024. Se carga primero una [imagen ligera](web/public/models/parque/parque-inicial.webp) y se incorporan las parcelas de alta resolución al acercar la cámara. La vista alternativa de Canvas 2D emplea el mismo registro de coordenadas y el mismo reloj de carrera. La cámara de televisión recorre puestos fijos de los tres sectores y cambia al box del equipo durante el servicio. El circuito dispone de una exportación ligera para renderizado por software. [Circuito GLB](web/public/models/monza_2024.glb) · [Circuito ligero](web/public/models/monza_ligera.glb) · [Parque GLB](web/public/models/parque_monza.glb) · [Coche GLB](web/public/models/monoplaza.glb)

**Regenerar las fuentes.** El script de animación reconstruye la carrera con semilla 949531 a 24 fps. El archivo animado incluido y la película nativa son referencias anteriores. Los archivos distribuidos se pueden abrir directamente. Los siguientes comandos los reconstruyen desde la raíz con el entorno de Python de «Arrancar el simulador», Node 24 y Blender 5.3.

~~~powershell
npm.cmd --prefix web ci
blender -b --factory-startup --python-exit-code 1 -P assets/blender/parque_monza.py
blender -b assets/blender/monza_2024.blend --python-exit-code 1 -P assets/blender/modelar_monza.py
blender -b --factory-startup --python-exit-code 1 -P assets/blender/modelar_monza.py -- coche
blender -b assets/blender/monza_2024.blend --python-exit-code 1 -P assets/blender/animar_monza.py
~~~

Para volver a obtener los originales de AGEA y Poly Haven se necesita internet. El importador conserva las descargas en la carpeta indicada. Los siguientes comandos reconstruyen los mapas del terreno, el cielo, las parcelas de alta resolución y el atlas de árboles antes de volver a ejecutar Blender.

~~~powershell
$materiales = Join-Path $env:TEMP pitwall-materiales
uv run --script assets/blender/materiales_monza.py --cache $materiales --parte todo
blender -b --factory-startup --python-exit-code 1 -P assets/blender/hornear_arboles.py -- $materiales
uv run --script assets/blender/materiales_monza.py --cache $materiales --parte atlas
~~~

**Reproducir los vídeos.** El vídeo web usa la primera carrera con semilla 949531 a 64×. El guion muestra la salida, el choque y la avería sin cortes y después pasa a la meta. La película nativa usa cinco tomas de la carrera horneada. Con el simulador arrancado, Chromium de Playwright y FFmpeg instalados, ejecutar desde la raíz. Usar una carpeta nueva para los fotogramas de cada versión de la escena.

~~~powershell
node web/scripts/filmar-monza.mts http://127.0.0.1:3000 assets/vistas
$cuadros = Join-Path $env:TEMP ("pitwall-cine-" + [guid]::NewGuid())
blender -b assets/blender/carrera_monza.blend --python-exit-code 1 -P assets/blender/renderizar_monza.py -- --salida $cuadros --ancho 1280 --muestras 32
ffmpeg -framerate 24 -i "$cuadros/%05d.png" -c:v libx264 -pix_fmt yuv420p -crf 17 -movflags +faststart -y assets/vistas/monza-blender.mp4
~~~

[Panorámica con la carrera en marcha](assets/vistas/parque-monza.png) · [Cámara de persecución](assets/vistas/salida-monza.png) · [Carrera en seco](assets/vistas/directo-monza.png)

Las demostraciones se ejecutan con los datos incluidos en el clon. Para repetir el contraste de fiabilidad con las nueve rondas reservadas, ejecutar `uv run --script backend/pitwall/datos/fiabilidad_f1db.py --validar`. El importador conserva la misma revisión de F1DB para ajuste y reserva.

## Cómo cambiar de PC sin perder el punto de trabajo

Usar **una PC a la vez** para modificar la rama `main`. Cada PC tiene su propio clon. Los archivos y el relevo viajan por GitHub. En la segunda PC, clonar una sola vez desde la carpeta donde se guardan los proyectos.

```sh
git clone https://github.com/Diegomed11/F1-simulador.git
cd F1-simulador
git config --local user.name Diegomed11
git config --local user.email 204741475+Diegomed11@users.noreply.github.com
```

Estos ajustes se guardan sólo en ese clon. Para publicar desde la segunda PC, autenticar GitHub con la cuenta `Diegomed11` cuando Git solicite acceso.

**Al comenzar una sesión** en cualquiera de las PCs, ejecutar desde su clon:

```sh
git status -sb
git pull --ff-only origin main
git log -1 --oneline
```

El `pull` corresponde a una copia limpia en `main`. Si el primer comando muestra cambios locales o una rama diferente, inspeccionarlos primero. Si ambas PCs avanzaron por separado, conservar los cambios de ambas y resolver la divergencia antes de continuar. Leer el relevo vigente y seguir «Primer paso en la otra PC».

**Al terminar cada bloque de trabajo**, incluso si un hito quedó a medias:

1. Actualizar el relevo al inicio de este README con fecha, avance, archivos relevantes, comando de prueba y resultado, pendientes, bloqueos y **una acción concreta para retomar**. Actualizar los comandos de instalación si cambian dependencias.
2. Revisar `git status -sb` y `git diff`. Agregar por nombre los archivos del proyecto y el README. Mantener fuera las credenciales, entornos virtuales, cachés, `node_modules` y copias temporales de Blender.
3. Revisar `git diff --cached --stat` y la identidad de autor y confirmador con `git var GIT_AUTHOR_IDENT` y `git var GIT_COMMITTER_IDENT`. Ambos deben corresponder a **Diegomed11**, con el correo verificado o noreply de esa cuenta.
4. Hacer un commit descriptivo y ejecutar `git push origin main`. Mantener a **Diegomed11 como único autor** de los commits del proyecto. No añadir firmas de coautoría ni invitar colaboradores.
5. Verificar `git rev-parse HEAD` y `git ls-remote origin refs/heads/main`. Ambos hashes deben coincidir. Si el push falla, informar en qué PC y commit están los cambios locales y resolver la sincronización antes de entregar el relevo a la otra PC.

**Si una sesión termina de golpe**, la otra PC puede recuperar hasta el último commit publicado. Conviene cerrar y subir cada bloque comprobable, incluso dentro de un mismo hito.
