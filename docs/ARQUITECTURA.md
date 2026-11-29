# Arquitectura del port

El lanzador Jo Engine arranca desde CD y prepara el traspaso. Después, un kernel pequeño mantiene los servicios requeridos por el programa SH-2 original. El motor conserva su distribución de código y datos; los parches se aplican sobre bytes y referencias verificados.

Esta descripción incorpora v7 de carga de selección, sobre el candidato B
de CD/arranque. Los resultados
históricos mantienen sus propios discos y mapas. La incidencia de latencia y
el bloqueo físico reportado se delimitan en
[INCIDENCIA_CD_Y_ARRANQUE.md](INCIDENCIA_CD_Y_ARRANQUE.md); la integridad del
kernel y la llegada a una escena no equivalen a validar toda la usabilidad.
La entrega B se denomina v6 CD Diagnóstico; v7 añade la optimización descrita
en [OPTIMIZACION_CARGA_SELECCION.md](OPTIMIZACION_CARGA_SELECCION.md).
Ambas conservan el ABI del informe v5/208. La confirmación física del usuario
corresponde a la entrega anterior y se registra por separado de v7.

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

La v7 actual tiene **9.192 bytes inicializados** y termina, incluido su estado,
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

La lectura sigue siendo síncrona. El servicio VBlank puede muestrear botones y
procesar crédito mientras el planificador original espera CD. La toma de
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

Esta política no mide el tiempo transcurrido con otro reloj. ACCT sigue teniendo una ruta CD independiente sin envolver; la primera CAPA ocurre antes de la muestra inicial de la guarda. Los éxitos observados no amplían por sí solos esa cobertura. Una fase 5 en el informe de la última lectura ordinaria no excluye trabajo de esas rutas ni acredita que la escena esté atendiendo acciones humanas.

El informe actual v5/208 conserva un registro de archivo con FNV. R0 cuenta ajustes RTC y R1 almacena acciones pendientes en formato de juego, P1 alto/P2 bajo, máscara `0x0f000f00`. El histórico v4 mantiene la representación START `0x30`. En fase terminal, ambas palabras son registros atrapados; el parser valida perfil, tamaño, flags, máscaras y alias antes de interpretarlas. Se resuelven todas las direcciones desde el manifiesto correspondiente.

## Evidencia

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
