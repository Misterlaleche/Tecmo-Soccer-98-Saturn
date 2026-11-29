# Arquitectura del port

El lanzador Jo Engine arranca desde CD y prepara el traspaso. Después, un kernel pequeño mantiene los servicios requeridos por el programa SH-2 original. El motor conserva su distribución de código y datos; los parches se aplican sobre bytes y referencias verificados.

## Memoria y vida de la inicialización

| Rango | Uso |
|---|---|
| `0x06000000..0x06000b00` | Servicios retail preservados antes de entrar en el motor |
| `0x06000d00..0x06003d00` | Reserva de código, datos y estado del kernel residente |
| `0x06003d00..0x06004000` | Ventana privada equivalente a servicios/datos ST-V `0x600..0x900` |
| `0x06004000..0x060fc000` | Copia completa de `EPR[0x4000..0xfc000)`: 992 KiB |
| `0x00200000..0x002f8000` | Preparación del programa; reutilizable tras el traspaso |
| `0x00280000` | Staging inicial de KERNEL, instalado antes de preparar el programa completo |
| `0x002fe000` | Informe del cargador |
| `0x002fef00` | Pila de transición |
| `0x002ff000..0x002ff218` | TRANSFER del perfil temporal: 84 bytes de transición y 452 de inicialización |

`--transient-boot` deja un trampolín de 12 bytes en `0x06000d00` y mueve únicamente la inicialización de un solo uso a `0x002ff054`. Esta termina con un salto sin retorno al programa original. Ningún callback o servicio posterior apunta a esa página temporal. Las referencias y la cota conservadora de pila de 60 bytes fueron revisadas sobre el código enlazado.

Se emite un único ELF con secciones residentes y temporales. Las exportaciones de KERNEL y TRANSFER se realizan por separado, se comparan con esas secciones y se verifican por tamaño/FNV antes del traspaso. La preparación conserva el orden que permite instalar KERNEL antes de que PROGRAM reutilice su staging.

Mover el cuerpo y dejar el trampolín recupera 440 bytes; el servicio de tiempo completo añade 320 frente al subconjunto anterior. El perfil actual tiene 9.096 bytes inicializados y termina, incluido su estado, en `0x06003c84`: quedan 124 bytes. Las fronteras de la BIOS, la ventana privada y el programa no cambian. El camino anterior sin la opción temporal sigue disponible; el enlazador siempre exige que el residente quepa.

El arranque original borra `0x060764d0..0x06100000` como BSS y prepara VDP1. La copia completa inicial y la identidad posterior de las regiones persistentes se verifican en fases distintas. La liberación de TRANSFER se basa en su vida terminada, no en suponer que el arranque borra inmediatamente LWRAM.

## Parches y servicios

Las referencias demostradas a servicios/datos ST-V se desplazan `+0x3700` hacia la ventana privada. Las entradas comunes de BIOS Saturn, entre ellas `0x248`, `0x250`, `0x280`, `0x300`, `0x320` y `0x344`, se conservan.

El adaptador de archivos sustituye la inicialización `0x06009614`, lectura normal `0x060096bc` y lectura protegida `0x06009764`. El lector accede al controlador CD con memoria temporal de 2 KiB, capacidad comprobada y búsquedas ISO9660 acotadas.

Las tres salidas protegidas demostradas, `TECMO.DAT`, `TITLE_W.BIN` y `TITLE_S.BIN`, se preparan fuera de Saturn. Los otros 231 recursos se exportan en orden de CPU. Su clasificación de protección no está establecida en conjunto.

Los stubs desconocidos se enlazan en secciones independientes. El perfil actual mantiene `0x630` para el rechazo RTC y `0x688` como destino de errores del adaptador de tiempos. No devuelve un éxito simulado a un selector desconocido. Cada rama y binding se comprueba sobre el ELF/BIN real; los manifiestos antiguos con tabla indexada siguen siendo legibles.

## Reset, entrada y respaldo

`0x628` reconstruye el estado retail necesario después del cargador, restaura vectores/callbacks y verifica sus precondiciones. El programa instala después su pila, GBR y bucle propios.

`0x610` lee mandos digitales Saturn, procesa entradas/créditos y publica una sombra JAMMA activa baja de 12 bytes para el empaquetador SGL original. `--input-before-intback` adelanta este servicio a la petición asíncrona de SGL dentro del VBlank. La modificación de 60 bytes conserva ambas rutas, la espera FRT y el callback posterior; mantiene el guard SMPC y la restauración PIO. El arranque fresco `run16` verificó 9.631 muestras en 9.631 interrupciones, sin ocupado.

SGL calcula flancos cada VBlank y el juego los copia después de volver del planificador. Una carga CD puede consumir un flanco completo antes de esa copia. El productor posterior a `0x610` retiene los flancos frescos de A/B/C/START de ambos jugadores; el consumidor al final de la captura original sustituye únicamente la máscara `0x0f000f00` bajo una breve máscara de interrupciones y conserva el SR completo. Sustituir, en vez de añadir, evita una entrega duplicada por SGL retrasado. El perfil v5 está integrado; `--action-edge-latch` extiende explícitamente el perfil START. Sin esa opción, v4 conserva su máscara anterior `0x08000800`. La palabra pendiente comparte el alias `report+68`; no añade BSS. Los flancos iguales se fusionan y no se conserva orden ni se identifica la escena destino.

`0x63c/0x644/0x674` usan 512 bytes privados de puntuaciones y 32 de estadísticas, con el empaquetado big-endian y bus espaciado originales. Los ceros iniciales fallan deliberadamente el checksum, para que el juego inicialice sus valores por defecto. No se escribe al backup físico de Saturn; la persistencia entre arranques sigue pendiente.

## Tiempos completos

El reloj canónico es `TwcStvFrameState.clock_counter`. `--timing-full` usa ese reloj para marcas `00/10/11` y acumulación `01/20/21`. Los campos no alineados del registro seleccionado se acceden por bytes; se conservan máximo, mínimo con cero como valor no inicializado y la regla original sobre bit31 al sumar. `01` actualiza además el total de sesión global.

La validación de slot/comando conserva fallos explícitos. El wrapper restaura R4, PR, SP y R8 antes de la trampa. No reconstruye los contadores opcionales de inicios/continuaciones a partir del informe de entrada. `--timing-begin` queda como perfil histórico, incompatible con `--timing-full`; ambas opciones exigen respaldo nativo.

La evidencia de cierre se obtiene de estados y de un baseline inmediato con duraciones cero. El reloj capturado puede avanzar después de cada llamada. Los instantes reconstruidos desde marca más duración son inferencias condicionadas; el informe residente no se amplía con un log de invocaciones.

## Tablas, sonido y RTC durante CD

ACCT y CAPA se cargan desde fragmentos intactos del programa en CD, se comprueba su FNV y se llama a los analizadores originales. El puente de sonido traduce el bit de puerto arcade a `SNDON`/`SNDOFF` y mantiene el flujo del controlador original. Una captura neutral breve ya contiene PCM variable, con continuidad e identidad comprobadas; la corrección de música/efectos y el audio físico se evalúan por separado.

La guarda original RTC es cooperativa. El lector síncrono impide reanudar esa tarea mientras las interrupciones actualizan el reloj. La adaptación verifica su identidad y predicado antes de leer y solo establece una nueva observación tras lectura/FNV completados y una segunda comprobación de identidad/R13. La guarda y su decisión permanecen; la traza solo redirige el envío destructivo a una parada.

Esta política no mide el tiempo transcurrido con otro reloj. ACCT sigue teniendo una ruta CD independiente sin envolver; la primera CAPA ocurre antes de la muestra inicial de la guarda. Los éxitos observados no amplían por sí solos esa cobertura.

El informe actual v5/208 conserva un registro de archivo con FNV. R0 cuenta ajustes RTC y R1 almacena acciones pendientes en formato de juego, P1 alto/P2 bajo, máscara `0x0f000f00`. El histórico v4 mantiene la representación START `0x30`. En fase terminal, ambas palabras son registros atrapados; el parser valida perfil, tamaño, flags, máscaras y alias antes de interpretarlas. Se resuelven todas las direcciones desde el manifiesto correspondiente.

## Evidencia

`run.json` identifica disco, firmware, estado fuente y argumentos; los estados Mednafen contienen la memoria observada. Los inspectores cotejan kernel, programa parcheado, bindings y reportes con el mismo build. El índice [full_timing_run_index.json](evidence/full_timing_run_index.json) conserva las capturas del nuevo perfil y sus linajes. Los datos binarios permanecen en los checkpoints de trabajo o se reconstruyen; el repositorio conserva fuentes y evidencia textual.
