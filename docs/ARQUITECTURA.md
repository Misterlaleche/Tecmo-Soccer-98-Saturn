# Arquitectura del port

El lanzador Jo Engine arranca desde CD y prepara el traspaso. Después, un kernel pequeño mantiene los servicios requeridos por el programa SH-2 original. El motor conserva su distribución de código y datos; los parches se aplican sobre bytes y referencias verificados.

Esta descripción incorpora el modo consola v8 sobre la optimización v7 de
carga de selección y el candidato B de CD/arranque. El build C v8 añade menú,
opciones persistentes y centrado CRT; sus pruebas de ejecución están en
[runtime/README.md](evidence/console_v8_20261129/runtime/README.md), y sus
contratos en [STATIC_AUDIT.md](evidence/console_v8_20261129/static/STATIC_AUDIT.md).
Los resultados históricos mantienen sus propios discos y mapas. La incidencia de latencia y
el bloqueo físico reportado se delimitan en
[INCIDENCIA_CD_Y_ARRANQUE.md](INCIDENCIA_CD_Y_ARRANQUE.md); la integridad del
kernel y la llegada a una escena no equivalen a validar toda la usabilidad.
La entrega B se denomina v6 CD Diagnóstico; v7 añade la optimización descrita
en [OPTIMIZACION_CARGA_SELECCION.md](OPTIMIZACION_CARGA_SELECCION.md).
Las versiones v6/v7/v8 conservan el ABI del informe v5/208. La confirmación
física del usuario corresponde a la entrega anterior a v7; no se extiende a v8.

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

V8 reutiliza regiones verificadas del programa y del staging, después de que
termine su uso previo. Las reservas adicionales son:

| Rango | Uso v8 |
|---|---|
| `0x06008a9e..0x06008ba0` | Auxiliar de 258 bytes en el antiguo poll, incluidos literales compartidos reubicados |
| `0x06008e88..0x060094cc` | Región residente de consola de 1.604 bytes, sustituyendo renderizadores de crédito |
| `0x06009480..0x060094c0` | Estado de consola de 64 bytes, dentro de la región anterior |
| `0x00200000..0x00210000` | Overlay temporal de interfaz, código/datos/BSS |
| `0x00210000..0x00214000` | LIB de BIOS BUP, 16.384 bytes |
| `0x00214000..0x00216078` | WORK de BIOS BUP, 8.312 bytes; fin reservado `0x00216100` |

El build C v8 tiene **9.136 bytes inicializados de kernel**, fin residente
`0x06003cbc` y **68 bytes libres**. El overlay inicializado mide **4.996 bytes**,
FNV-1a `0779bc58`, entrada `0x00200010`; sus 148 bytes de BSS llevan el final a
`0x00201418`. El código/datos residentes de consola termina en `0x06009474`,
dejando 12 bytes antes del estado. El auxiliar llena su espacio de código hasta
los literales de `0x06008b90`. Estas cifras corresponden al build C congelado,
no a la suma de tamaños aislados de objetos.

`--transient-boot` deja un trampolín de 12 bytes en `0x06000d00` y mueve únicamente la inicialización de un solo uso a `0x002ff054`. Esta termina con un salto sin retorno al programa original. Ningún callback o servicio posterior apunta a esa página temporal. Las referencias y la cota conservadora de pila de 60 bytes fueron revisadas sobre el código enlazado.

Se emite un único ELF con secciones residentes y temporales. Las exportaciones de KERNEL y TRANSFER se realizan por separado, se comparan con esas secciones y se verifican por tamaño/FNV antes del traspaso. La preparación conserva el orden que permite instalar KERNEL antes de que PROGRAM reutilice su staging.

La v7 histórica tiene **9.192 bytes inicializados** y termina, incluido su estado,
en `0x06003cf4`, con **12 bytes libres**. Añade 24 bytes de código y cuatro de
estado frente a B, sin mover las fronteras. El manifiesto congelado v7 resuelve
las direcciones nuevas, incluido el informe en `0x060030e8`.

Mover el cuerpo y dejar el trampolín recuperó 440 bytes; el servicio de tiempo
completo añadió 320 frente al subconjunto anterior. El candidato B tiene
**9.168 bytes inicializados** y termina, incluido su estado, en
`0x06003cd8`: quedan **40 bytes**. Los 9.096 bytes, fin `0x06003c84` y margen
de 124 corresponden al v5 anterior. Las fronteras de BIOS, ventana privada y
programa no cambian. El enlazador rechaza cualquier combinación que no quepa;
los perfiles históricos deben recuperarse con sus propias fuentes. El
[manifiesto B congelado](evidence/cd_latency_20261129/build_b/payload_manifest.json)
fija las direcciones que deben usar sus inspectores.

El arranque original borra `0x060764d0..0x06100000` como BSS y prepara VDP1. La copia completa inicial y la identidad posterior de las regiones persistentes se verifican en fases distintas. La liberación de TRANSFER se basa en su vida terminada, no en suponer que el arranque borra inmediatamente LWRAM.

## Parches y servicios

Las referencias demostradas a servicios/datos ST-V se desplazan `+0x3700` hacia la ventana privada. Las entradas comunes de BIOS Saturn, entre ellas `0x248`, `0x250`, `0x280`, `0x300`, `0x320` y `0x344`, se conservan.

El adaptador de archivos sustituye la inicialización `0x06009614`, lectura normal `0x060096bc` y lectura protegida `0x06009764`. El lector accede al controlador CD con memoria temporal de 2 KiB, capacidad comprobada y búsquedas ISO9660 acotadas.

Las tres salidas protegidas demostradas, `TECMO.DAT`, `TITLE_W.BIN` y `TITLE_S.BIN`, se preparan fuera de Saturn. Los otros 231 recursos se exportan en orden de CPU. Su clasificación de protección no está establecida en conjunto.

Los stubs desconocidos se enlazan en secciones independientes. El perfil actual mantiene `0x630` para el rechazo RTC y `0x688` como destino de errores del adaptador de tiempos. No devuelve un éxito simulado a un selector desconocido. Cada rama y binding se comprueba sobre el ELF/BIN real; los manifiestos antiguos con tabla indexada siguen siendo legibles.

## CD síncrono y progreso del juego

El controlador B espera `CSCT` antes de consultar cuántos sectores hay; limpia
el evento antes de emitir la consulta y exige la cantidad exacta solicitada.
La sección de comando/respuesta guarda SR, enmascara interrupciones, consume
CR1..CR4 y restaura el valor previo también en los fallos. Las esperas de
sectores, DRDY y EHST y la lectura FIFO quedan fuera de esa sección. DRDY se
limpia antes de GET y después de observarlo; EHST, antes de DataEnd. Se
conservan límites y errores explícitos. El ensamblador de `ldc` declara efectos
sobre memoria y el bit T. El protocolo y las fuentes Sega están enlazados en
el [informe de la incidencia](INCIDENCIA_CD_Y_ARRANQUE.md).

El lector conserva 12 bytes de metadatos validados: LBA raíz, tamaño y sector
de la última coincidencia. Busca desde esa pista y permite una sola vuelta
acotada del directorio; `twc_cd_reader_reset` invalida la caché al inicializar.
El búfer reutilizable sigue siendo de 2 KiB. Se mantienen las comprobaciones
de PVD, endianidad, rango, nombre y estructura de registros. La propuesta de
retener sectores en otra partición del CD no forma parte de B.

En v7 esos metadatos ocupan 16 bytes: LBA y tamaño raíz más ocho pistas de un
byte, elegidas por `(name[0] ^ name[1]) & 7` tras validar un nombre no vacío.
El máximo raíz de 64 KiB limita las pistas relativas a 0..31. Las colisiones
solo cambian el inicio de la búsqueda; no se cachean registros ni extensiones.
Los fallos conservan las pistas anteriores y la inicialización borra todas.
Los lotes completos crecen a 96 sectores sin aumentar el scratch de 2 KiB.
El reset por lote usa `0x4804`: borra datos de todas las particiones bajo
propiedad exclusiva del CD, manteniendo filtros/conexiones y la secuencia
restante de validaciones y eventos. Los informes de protocolo y memoria están
en la documentación de v7.

La lectura sigue siendo síncrona. El servicio VBlank puede muestrear botones
mientras el planificador original espera CD; en perfiles arcade también
procesa crédito, y en v8 la política de monedas está deshabilitada. La toma de
entrada del juego ocurre después de ese planificador; la retención de flancos
ayuda a entregarlos al volver, pero no hace avanzar sus consumidores durante
la espera. En la comparación de una misma carga, B reduce el déficit de vueltas
del juego de 104 a 52. Ese resultado no mide todas las cargas ni el arranque
completo, y no separa la contribución de cada cambio B.

## Reset, entrada y respaldo

`0x628` reconstruye el estado retail necesario después del cargador, restaura vectores/callbacks y verifica sus precondiciones. El programa instala después su pila, GBR y bucle propios.

El cargador muestra etapas, errores y siete palabras de BIOS desde que vuelve
`jo_core_init`, antes de las cargas y de cada parte del takeover. Su diagnóstico
usa el mapa de texto Jo en `0x25e76000..0x25e78000`, de 64×64 celdas de una
palabra, y la fuente de 8×8/4 bpp en `0x25e60000..0x25e62000`, con
`PNCN0 = 0xc00c`. Son supuestos fijos del SDK suministrado. Después del takeover
solo se escriben celdas directamente; no se invocan callbacks ni servicios Jo.
El helper residente añade 64 bytes de código y cero BSS, y solo imprime
`62801..62803` en la primera llamada de reset, mientras ese mapa sigue siendo
válido. No se usa para trampas genéricas ni errores posteriores del juego.
Véase [BOOT_DIAGNOSTICS.md](../native_cd_r03/original_boot/BOOT_DIAGNOSTICS.md).

`0x610` lee mandos digitales Saturn y publica una sombra JAMMA activa baja de 12 bytes para el empaquetador SGL original. Su política de monedas depende de `TWC_CONSOLE_MODE`: con valor 1 no produce créditos, colas ni eventos de moneda; con valor 0 conserva el perfil arcade. `--input-before-intback` adelanta este servicio a la petición asíncrona de SGL dentro del VBlank. La modificación de 60 bytes conserva ambas rutas, la espera FRT y el callback posterior; mantiene el guard SMPC y la restauración PIO. El arranque fresco histórico `run16` verificó 9.631 muestras en 9.631 interrupciones, sin ocupado.

SGL calcula flancos cada VBlank y el juego los copia después de volver del planificador. Una carga CD puede consumir un flanco completo antes de esa copia. El productor posterior a `0x610` retiene los flancos frescos de A/B/C/START de ambos jugadores; el consumidor al final de la captura original sustituye únicamente la máscara `0x0f000f00` bajo una breve máscara de interrupciones y conserva el SR completo. Sustituir, en vez de añadir, evita una entrega duplicada por SGL retrasado. El perfil v5 está integrado; `--action-edge-latch` extiende explícitamente el perfil START. Sin esa opción, v4 conserva su máscara anterior `0x08000800`. La palabra pendiente comparte el alias `report+68`; no añade BSS. Los flancos iguales se fusionan y no se conserva orden ni se identifica la escena destino.

`0x63c/0x644/0x674` usan 512 bytes privados de puntuaciones y 32 de estadísticas, con el empaquetado big-endian y bus espaciado originales. Los ceros iniciales fallan deliberadamente el checksum, para que el juego inicialice sus valores por defecto. Ese respaldo ST-V sigue siendo volátil. V8 añade persistencia separada para opciones y centrado mediante BIOS BUP; no convierte puntuaciones o estadísticas en datos persistentes.

## Menú de consola, opciones y respaldo v8

`--console-mode` es un perfil explícito. El poll residente registra qué jugador
pulsó Start. Fuera del título, deja terminar la limpieza de la escena original;
el coordinador vuelve al título y abre el menú. En el título espera el DMA
original `0x0605d3cc` antes de cargar el overlay en staging ya consumido. Su
cabecera, longitud y FNV se validan antes de la llamada. Cada entrada del módulo
borra su BSS; el gateway, el dispatcher y el estado de 64 bytes permanecen en
HWRAM cuando el juego vuelve a reutilizar LWRAM.

El modo 0 carga preferencias al terminar la inicialización de archivos; no
dibuja ni llama prematuramente a la conversión de opciones. El modo 1 ofrece
New Game y Options, espera la liberación de la pulsación de apertura y devuelve
0 o una máscara P1/P2. Sólo la aceptación de New Game llama al servicio real
`0x664`, comprueba cada respuesta y publica los jugadores seleccionados. La
elegibilidad no requiere créditos y sus contadores siguen en cero. L está
desasignado de moneda tanto en el mapa físico como en los bits lógicos.

La región de crédito conserva un RTS/NOP en `0x06008e88`. De sus 19 callers
auditados, tres desaparecen con el poll sustituido y los otros 16 se redirigen
a ese retorno conservando el delay slot. El auxiliar reubica explícitamente
los literales compartidos con código anterior. Se comprueban sus bytes previos
y los límites de cada sección; no se reserva una región sólo por contener ceros.

Options edita un borrador de cfg0 Difficulty, cfg1 Play Time, cfg4 V-Goal y
cfg5 Penalty. Los ocho bytes se publican en `0x06003e9e..0x06003ea6` y la rutina
original `0x0600506a` deriva los valores de partida. En el arranque se usa la
llamada normal del juego; tras Save & Exit se invoca únicamente después de
guardar con éxito. Default restaura `01 01 01 01 01 01 00 00` y X/Y cero en el
borrador. B descarta cambios; aceptar CRT sólo modifica ese borrador.

El archivo interno `TWC98OPTION` ocupa 20 bytes: `TWCO`, versión 1, cuenta 8,
X/Y con signo, ocho índices y FNV-1a32 big-endian. La API devuelve 0 en éxito,
1 al cargar un archivo ausente y errores negativos en los demás fallos. Exige
nombre exacto, una coincidencia y tamaño 20 antes de leer. Un archivo existente
sólo se reemplaza si su formato propio es válido. Write, Verify de BIOS,
consulta de directorio, lectura y comparación completa deben terminar bien.
El módulo no formatea ni borra archivos y conserva el destino ante fallo de carga.

La inicialización BUP se obtiene de `0x06000358`. La tabla resultante de
`0x06000354` reside al principio de **WORK `0x00214000`**, mientras que sus
entradas apuntan a LIB. Esa colocación fue comprobada sobre la BIOS exacta y
corrigió la primera guarda, que rechazaba una tabla válida por buscarla en LIB.
Se reservan los 8.312 bytes de WORK indicados por STN-52. El protocolo consulta
RESET por INTBACK, espera SF/PDE inactivos, enmascara y revalida, deshabilita
RESET antes de BUP y sólo lo habilita al terminar si estaba habilitado al entrar.
Se restauran SR y el vector previo de la tabla, y las esperas son acotadas.
Los contratos, errores y fuentes Sega están en
[la auditoría de almacenamiento](evidence/console_v8_20261129/static/storage/STORAGE_REVIEW.md).

La lectura desde `c_cold_restore24`, con sólo el BKR interno copiado de
`c_saved3`, recupera Hard/120/60/5 Kick & SD y CRT `(4,-3)` sin savestate.
Esto acredita persistencia entre procesos de Mednafen para ese archivo y BIOS;
la comprobación en Saturn físico sigue separada.

## CRT y carteles del attract v8

El centrado usa X/Y lógicos de −16 a +16. Se deriva de las sombras originales
en cada publicación: VDP1/NBG usan escala 2 en el modo 704×448 entrelazado, y
RBG usa escala 1 en sus coordenadas 352×224. Se conservan el system clipping
físico y los parámetros originales; dos búferes residentes de 32 bytes sirven
las fuentes de la segunda ventana VDP1. El cálculo cubre también el line-scroll
horizontal observado. Options y CRT retienen la capa de fuente NBG0 y ocultan
temporalmente las demás prioridades; la siguiente publicación original las
restaura al salir.

Las cuatro esquinas y la cancelación están comprobadas en la pantalla CRT del
build C. En `c_field_controls3`, el offset `(4,-3)` se refleja en VDP1, NBG y
ambas tablas RBG, incluida su ecuación de muestreo. La validación no equivale a
una comparación física de píxeles con una simulación idéntica centrada. El
comportamiento de bordes expuestos depende de la escena, y la pantalla de
ajuste no consume una segunda ventana aunque se comprueben sus búferes.

Los cuatro guiones attract contienen 112 carteles identificados. Cada WAIT
seleccionado conserva una guarda de contexto y pasa a 181 o 184 periodos según
el fade-in, para un objetivo de 180 periodos de brillo completo. Se conservan
las otras esperas y el reloj de partido. La medición de duración real está
pendiente en este checkpoint; el valor nominal de unos tres segundos a 60 Hz
no sustituye esa observación. Véanse
[contratos estáticos](evidence/console_v8_20261129/static/STATIC_AUDIT.md) y
[resultados de ejecución](evidence/console_v8_20261129/runtime/README.md).

## Tiempos completos

El reloj canónico es `TwcStvFrameState.clock_counter`. `--timing-full` usa ese reloj para marcas `00/10/11` y acumulación `01/20/21`. Los campos no alineados del registro seleccionado se acceden por bytes; se conservan máximo, mínimo con cero como valor no inicializado y la regla original sobre bit31 al sumar. `01` actualiza además el total de sesión global.

La validación de slot/comando conserva fallos explícitos. El wrapper restaura R4, PR, SP y R8 antes de la trampa. No reconstruye los contadores opcionales de inicios/continuaciones a partir del informe de entrada. `--timing-begin` queda como perfil histórico, incompatible con `--timing-full`; ambas opciones exigen respaldo nativo.

La evidencia de cierre se obtiene de estados y de un baseline inmediato con duraciones cero. El reloj capturado puede avanzar después de cada llamada. Los instantes reconstruidos desde marca más duración son inferencias condicionadas; el informe residente no se amplía con un log de invocaciones.

## Tablas, sonido y RTC durante CD

ACCT y CAPA se cargan desde fragmentos intactos del programa en CD, se comprueba su FNV y se llama a los analizadores originales. El puente de sonido traduce el bit de puerto arcade a `SNDON`/`SNDOFF` y mantiene el flujo del controlador original. Una captura neutral breve ya contiene PCM variable, con continuidad e identidad comprobadas; la corrección de música/efectos y el audio físico se evalúan por separado.

La guarda original RTC es cooperativa. El lector síncrono impide reanudar esa tarea mientras las interrupciones actualizan el reloj. La adaptación verifica su identidad y predicado antes de leer y solo establece una nueva observación tras lectura/FNV completados y una segunda comprobación de identidad/R13. La guarda y su decisión permanecen; la traza solo redirige el envío destructivo a una parada.

Esta política no mide el tiempo transcurrido con otro reloj. ACCT sigue teniendo una ruta CD independiente sin envolver; la primera CAPA ocurre antes de la muestra inicial de la guarda. Los éxitos observados no amplían por sí solos esa cobertura. Una fase 5 en el informe de la última lectura ordinaria no excluye trabajo de esas rutas ni acredita que la escena esté atendiendo acciones humanas.

El informe actual v5/208 conserva un registro de archivo con FNV. R0 cuenta ajustes RTC y R1 almacena acciones pendientes en formato de juego, P1 alto/P2 bajo, máscara `0x0f000f00`. El histórico v4 mantiene la representación START `0x30`. En fase terminal, ambas palabras son registros atrapados; el parser valida perfil, tamaño, flags, máscaras y alias antes de interpretarlas. Se resuelven todas las direcciones desde el manifiesto correspondiente.

## Evidencia

El build C v8 tiene BIN SHA-256
`b19bef1cef7dd8ac846a5760d548ab706069908e05d0efd9fb2f58aa17e57e15`.
Su [índice runtime](evidence/console_v8_20261129/runtime/README.md) separa el
arranque frío, continuaciones, guardado, cancelación y campo. La
[auditoría estática](evidence/console_v8_20261129/static/STATIC_AUDIT.md) conserva
las identidades de fuentes y recibos de componentes; no los presenta como el
cierre de la suite completa ni del partido. El estado de esa aceptación y del
empaquetado se registra en [ESTADO.md](ESTADO.md).

`run.json` identifica disco, firmware, estado fuente y argumentos; los estados
Mednafen contienen la memoria observada. Los inspectores cotejan kernel,
programa parcheado, bindings y reportes con el mismo build. El índice histórico
[full_timing_run_index.json](evidence/full_timing_run_index.json) conserva sus
capturas y linajes. La evidencia actual de CD está en
[la comparación controlada](evidence/cd_latency_20261129/controlled_right_latency_comparison.json)
y el índice del [informe de la incidencia](INCIDENCIA_CD_Y_ARRANQUE.md).
Sus capturas B pertenecen al disco `fabd1b…`; la reconstrucción `375ef2…`
conserva los payloads, pero tiene una identidad de disco distinta. El informe
residente sigue siendo v5/208 y está en `0x060030d0` para B; el inspector debe
resolverlo desde su manifiesto, no reutilizar la dirección del v5 anterior.
Los binarios permanecen fuera de Git; el repositorio conserva fuentes y
evidencia textual sin reetiquetar recibos históricos.
