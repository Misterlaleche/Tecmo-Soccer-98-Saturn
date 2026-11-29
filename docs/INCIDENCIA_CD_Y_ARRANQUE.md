# Incidencia de latencia de CD y diagnóstico de arranque

Fecha: 29 de noviembre de 2026. Estado: comparación controlada de navegación y
dos ventanas breves de acciones del candidato B verificadas. La salida del
selector tras A y el retorno desde una secuencia de gol están observados. Las
pruebas descritas son de host y de Mednafen 1.32.1; no establecen usabilidad
general ni un partido completo B. El bloqueo comunicado por el usuario en
Saturn físico sigue pendiente de localización.

## 1. Qué cambia en la interpretación de v5

El usuario comunica dos síntomas: Saturn no supera la pantalla de Jo Engine y,
en Mednafen, las transiciones son muy lentas y los controles ordinarios parecen
no responder, aunque el crédito sí responde. La cobertura anterior de v5
comprobaba estados, servicios, contabilidad y algunas acciones; **no validaba la
usabilidad ni la latencia de las transiciones**. Esos resultados históricos
siguen siendo válidos dentro de su alcance, pero no justifican calificar el port
como jugable.

La investigación distingue dos ritmos. El servicio nativo de entrada sigue
recibiendo interrupciones de VBlank mientras una lectura síncrona de CD retiene
al planificador del juego. El crédito puede procesarse por esa vía; la copia de
entrada que usa el juego original debe esperar a que termine el trabajo del
planificador. En el código World Cup comprobado, la llamada al planificador en
`0x0600417c` precede a la toma de entrada en `0x0600418e`, y el contador del bucle
principal se incrementa en `0x0600419e..0x060041a2`. Por eso el avance del
muestreo o de los créditos no demuestra que el juego esté atendiendo una
dirección o una acción en ese instante. Evidencias E1 y E2.

En el intervalo v5 `run35_right_load` → `run36_a_pending` se observan **112
entradas nativas y cero iteraciones nuevas del bucle principal**. El mando
nativo ya está liberado, pero la copia del juego conserva `held = 0x8000`; A
permanece pendiente. El PC maestro está dentro del comando de CD enlazado.
Otros intervalos de partido sin nuevas lecturas avanzan una iteración del juego
por entrada nativa. Esto apoya un bloqueo durante cargas y no demuestra una
ralentización global permanente del bucle. Evidencias E1 y E2.

La medida utilizada es `D = incremento de entradas nativas − incremento de
iteraciones del juego`. Es un déficit de progreso en el intervalo observado,
no un recuento de imágenes perdidas ni una medición directa de latencia desde
el botón hasta el píxel. Los contadores nativos comienzan después de la
inicialización residente y no miden todo el arranque Jo/BIOS. Las diferencias
entre arranques independientes no se presentan como continuidad.

## 2. Identidad del candidato normal B

El candidato congelado está en `/tmp/tecmo-user-bug/build_b`. Sus identificadores
proceden de `build_report.json`, `payload_manifest.json` y
`disc_verification.json`; sus copias estables están enlazadas en E9:

| Artefacto | Bytes | SHA-256 |
| --- | ---: | --- |
| v5 histórico, `game.bin` | 19.197.024 | `c4127690f727b2f5c946ec4e04c3c1eb669c5a04d96d1237f306542ebf31560f` |
| B normal, `game.bin` | 19.199.376 | `fabd1bc77da8c3883618a3815b25e87b80a7ba3e4cbb460dfb060f3df2ed8608` |
| B normal, `build/kernel.bin` | 9.168 | `1be4fc0dd3259211d282c57aecefce9625766e2dace8bb02ebb42b9cad01170c` |
| B normal, `cd/PROGRAM.BIN` | 1.015.808 | `b10d37911f4160e09e1f9e1b96de49a8ba8738e9ae6fdb47498e274bbfd19571` |
| B normal, `build/transition.bin` | 536 | `1967e7062e36ce197c690fd63d5330ba2547cc9f3157ac053e22a9add428eca1` |

El mapa enlazado termina en `0x06003cd8`: quedan **40 bytes** hasta el límite
residente `0x06003d00`. La ventana privada sigue en
`0x06003d00..0x06004000`. No se amplía ninguna reserva. Se conserva el perfil
completo v5: entrada nativa antes de INTBACK, contabilidad nativa, rebasing RTC,
retención A/B/C/START, full timing y arranque transitorio.

Después de declarar el efecto sobre el bit T en el ensamblador de restauración
de SR, la reconstrucción produjo los mismos bytes de KERNEL, TRANSFER, PROGRAM,
`game.raw` y `game.ip.bin`. El BIN de disco reconstruido tiene SHA-256
`375ef20fa7894b8d14eda31b9bf75d1489798de8a20a1b7174632c3345884019`:
los metadatos ISO y la identidad del disco completo son distintos. Las pruebas
de este informe siguen vinculadas al B congelado `fabd1b…`, no se reasignan a
otra imagen. Una nueva construcción puede volver a cambiar las marcas de
tiempo y el hash del disco. Evidencia E10.

## 3. Cambios de CD incluidos en B

### Esperar progreso del CD y proteger la transacción

La implementación anterior introducía una espera de vídeo por comando y
volvía a leer el PVD y el directorio raíz al buscar cada nombre. En el intervalo
histórico de dos archivos tras Right hubo 15 lotes: 11 correspondían a
metadatos y cuatro a datos. Se registraron 192 comandos. Ese intervalo es útil
para localizar trabajo repetido, pero no es el control de una sola carga usado
en la comparación posterior. Evidencia E1.

En [twc_cd_hw.c](../native_cd_r03/original_boot/backend/twc_cd_hw.c), las
consultas de cantidad de sectores esperan ahora un evento `CSCT`. El indicador
se limpia **antes** de consultar: un sector que llegue durante la respuesta
conserva su evento para la siguiente vuelta. El evento por sí solo no autoriza
la transferencia; se exige que el recuento devuelto sea exactamente el
solicitado. Se mantienen las comprobaciones de rango, las esperas acotadas y
los errores explícitos.

La sección que escribe el comando y recoge CR1..CR4 guarda SR, enmascara
interrupciones y restaura el SR anterior también en los fallos comprobados.
Las esperas de sectores, DRDY y finalización y la lectura FIFO quedan fuera de
esa sección. [twc_cd_io.h](../native_cd_r03/original_boot/backend/twc_cd_io.h)
declara los efectos de memoria y del bit T de las instrucciones `ldc`.

Antes de GET se limpia DRDY y se espera una señal nueva de preparación; después
de observarla se vuelve a limpiar. Tras consumir FIFO se limpia EHST, se emite
DataEnd y se espera su finalización. No se convierte una señal residual en una
transferencia correcta. La revisión independiente y el modelo de registros
comprobaron estas secuencias; no midieron el tiempo de respuesta de un CD o MODE
físico. Evidencia E3 y fuentes Sega de la sección 8.

### Conservar solo metadatos validados

[twc_cd_reader.c](../native_cd_r03/original_boot/backend/twc_cd_reader.c)
añade tres palabras de estado: LBA raíz, tamaño del directorio y sector donde
se encontró el último nombre. Se conservan únicamente metadatos ya validados;
el búfer de 2 KiB sigue siendo reutilizable. La siguiente búsqueda empieza por
esa pista y recorre, como máximo, una vuelta del directorio. `twc_cd_init`
invalida la información mediante `twc_cd_reader_reset`.

No se omiten los controles de PVD, endianidad, registros, extensiones, rango o
nombre inexistente. El cambio añade 12 bytes de BSS al lector. Los tests del
lector nuevo pasaron 35 comprobaciones, y el contrato anterior pasó otras 24
con la inicialización de la nueva caché en el fixture. Evidencia E4. El
prototipo que retendría sectores en otra partición del CD no forma parte de B.

## 4. Evidencia actual del candidato B

Todas estas capturas usan el BIN normal B identificado arriba. Los tiempos de
la primera columna son presupuestos del capturador en el host, no tiempos
medidos de una pantalla del juego.

| Captura | Observación comprobada | Alcance |
| --- | --- | --- |
| `csct_cache_boot60`, arranque limpio de 60 s | Reset devuelve 0; 2.779 entradas nativas, 675 iteraciones del juego; el estado final está en fase 4 sin error | Arranque y progreso durante una carga; no prueba un menú ya estable |
| `csct_cache_start`, rama de 35 s con crédito/START | P1 seleccionado; fase 5, error 0, reset 0 y 41 lecturas completadas | Crédito/START y llegada al selector; no un partido completo |
| `csct_cache_selector21`, rama de 21 s | Selector estable, equipos `[0,15]`, entradas liberadas, fase 5 | Punto de partida propio de B para controlar la navegación |
| `csct_cache_right_video` | P1 pasa de equipo 0 a 1; vídeo muestra JPN; termina en fase 5 con una lectura adicional | Un paso de navegación por Right y carga completada |
| `csct_cache_confirm_video` | Tras A abandona la espera del selector antes del timeout y entra en las cargas del partido | Observación de salida del menú; no se le asigna el recuento de comprobaciones de las acciones posteriores |

La aceptación de la navegación B contiene 12 comprobaciones: identidad del
residente, estados y recibos, evento SDL de pulsación/liberación, desplazamiento
de una columna en la cuadrícula original y ausencia de cambios de crédito o
selección provocados por la dirección. La etiqueta visible no sustituye la
comprobación del índice y del cursor originales. Evidencias E5 y E6.

La fase 5 del informe de archivos no es por sí sola un indicador general de
ausencia de E/S: los adaptadores pueden estar haciendo otras lecturas. La
identificación del selector se apoya también en la tarea y el cursor originales;
la comprobación de entrada a partido necesita evidencia específica de esa escena.

### Comparación controlada: el mismo archivo y los mismos equipos

El control v5 se preparó con los mismos equipos `[0,15]` y terminó en `[1,15]`.
Ambos intervalos empiezan y terminan en fase 5, completan exactamente una lectura
de `TEXTM1.DAT` de **55.668 bytes**, y contienen el mismo resultado en destino:
SHA-256 `77d2d0f463704bff389940622eaad58caf1bb4d91ab779ded2db6bfcb92368b5`.
Cada versión usa sus propios estados y su propio disco; no se carga un estado
v5 bajo el kernel B. Evidencias E6 y E8.

El informe conjunto supera 15 comprobaciones por versión y cuatro cruzadas.
También contrasta en LWRAM el archivo de origen `TEXTM0` y el del oponente
`TEXTM15`, que permanece igual en los cuatro extremos de la comparación. El
SHA-256 de `controlled_right_latency_comparison.json` es
`e0bdf058cf6b79ad4e1608dd5a78bbcd38f7fdc390b197b575fcec6ab21070cd`.

| Medida del intervalo | v5, mismo trabajo | B, mismo trabajo |
| --- | ---: | ---: |
| Entradas nativas / fotogramas registrados | 172 / 172 | 171 / 171 |
| Iteraciones del bucle original | 68 | 119 |
| Déficit `D` | 104 | 52 |
| Comandos de CD adicionales | 102 | 51 |
| Lecturas completadas adicionales | 1 | 1 |

Las ventanas difieren en un fotograma. Los temporizadores iniciales del selector
también difieren, permanecen positivos y avanzan exactamente con las 68/119
iteraciones observadas. La comparación evalúa el conjunto de cambios de B;
no separa la contribución de CSCT, la caché de directorio y las otras diferencias
del controlador.

**B reduce un 50 % el déficit de progreso observado en esta operación**, de
104 a 52 entradas, y emite la mitad de comandos en el intervalo. La equivalencia
aproximada en periodos de vídeo es de 1,74 a 0,87 segundos emulados. No es una
medición de tiempo de host ni demuestra que el arranque, todas las cargas o el
juego completo sean dos veces más rápidos. Tampoco equivale a medir con precisión
el instante de pulsación hasta el primer píxel de respuesta.

El resultado anterior de **196 entradas de déficit** pertenecía a otro intervalo
v5, con dos archivos. No es el denominador de esta reducción. El primer intento
de control que terminaba en fase 4 tampoco cerraba el mismo trabajo; se conserva
como observación, sin mezclarlo con la comparación completada. Evidencias E1 y E8.

### Retorno desde el gol y dos acciones concretas de B

Los estados de `csct_cache_match60` y del vídeo siguiente registraban marcador
0–1, reloj 79 y ningún actor humano activo. La pila y las instrucciones originales los sitúan
en la presentación posterior al gol: la secuencia pausa las tareas de juego y
borra temporalmente la puerta de selección. Las continuaciones sin botones
regresan al saque con el actor humano 10, de puerto 0, aunque esa puerta todavía
vale cero. El vídeo `csct_cache_active_video` muestra JPN–USA, 0–1, TIME 79 y
el indicador «1» del jugador. Es un contexto original que debe distinguirse del bloqueo síncrono
de CD descrito antes. Evidencia E11.

Desde ese estado B se capturaron A y después Right, con un estado manual real
durante cada pulsación y una autosave posterior con el botón liberado. La
aceptación pasa **25 comprobaciones** y su repetición independiente produjo el
mismo JSON, SHA-256
`55229c1ffc815ed479ee440c57909d041424e0913cbedcc48784b454b7ce36dc`.

| Prueba B | Consumo observado por el programa original | Progreso del intervalo |
| --- | --- | --- |
| A en el saque | `held = 0x0400`, rutina de acción `0x06024640`, retorno `0x060246ce` y caller `0x0601c99c`; contador 149, anterior al límite 300 | 41 entradas/41 vueltas hasta el estado mantenido; 160/160 hasta la liberación |
| Right con posesión | Mismo actor humano 8, puerto 0 y posesión 8; `held = 0x8000`, rumbo solicitado `0x4000`, retorno `0x0601b962` y caller `0x0601ae86` | 73 entradas/73 vueltas hasta el estado mantenido; 160/160 hasta la liberación |

Las dos ventanas completas tienen cero lecturas y cero comandos CD adicionales,
sin error registrado. A sale de la espera antes de su límite natural y deja
después la puerta activa, con el reloj avanzando. La espera acepta máscara
`0x0700` (A/B/C): la prueba no identifica un tiro o pase exclusivo de A. Right
consume la rama humana de dirección y escribe el valor exacto de la tabla
original; no se atribuye una distancia recorrida exclusivamente al botón sin
un control neutral equivalente. Los tramos de instrucciones se compararon
contra World Cup y el residente contra el KERNEL B congelado.

Estos resultados acreditan esas acciones y ese retorno de escena en B. No
convierten las ventanas breves en una validación de un partido entero, de todas
las acciones/contextos o de una latencia aceptable en cada transición.

## 5. Qué prueban las acciones retenidas de v5

Dos capturas de partido sobre el v5 congelado mantienen un botón y guardan un
estado manual real durante la pulsación. Right supera 12 comprobaciones y A
supera 13. En los puntos intermedios hay respectivamente 73/73 y 41/41 entradas
nativas/iteraciones del juego; ambas ramas terminan con los botones liberados y
sin nuevas lecturas de recursos. Evidencia E2.

En A, la pila de la tarea original conserva el retorno `0x0601a4d2`, la llamada
desde `0x0601a6b2` a `0x0601a138` y el argumento `R7 = 0xffff` específico de esa
rama. Los tramos de instrucciones contrastados coinciden con World Cup. Esto
establece que se ejecutó una acción original de A en esa escena; no se le asigna
sin más el nombre de tiro, pase o salto.

Right llega a la entrada original, pero el actor estaba en lógica de balón
libre, con posesión 22. Esa rama calcula una dirección contextual y no permite
atribuir el desplazamiento exclusivamente al botón sin un control neutral
comparable. Estas observaciones delimitan la entrega de entrada y la acción
concreta; no certifican movimiento completo ni usabilidad del candidato B.

## 6. Diagnóstico visible para localizar el arranque físico

La pantalla nueva muestra el contador de 120 callbacks, una etapa antes de cada
operación potencialmente bloqueante de KERNEL/PROGRAM/TRANSFER, los bits
parciales del takeover, errores completos y siete palabras reales de BIOS. La
lectura previa de BIOS es informativa: la guarda residente existente sigue
decidiendo si puede continuar. Fuentes:
[main.c](../native_cd_r03/original_boot/main.c),
[boot_status.h](../native_cd_r03/original_boot/boot_status.h) y
[BOOT_DIAGNOSTICS.md](../native_cd_r03/original_boot/BOOT_DIAGNOSTICS.md).

Los valores se escriben directamente en el mapa de texto conservado de Jo
Engine. El código residente solo dibuja los fallos `62801..62803` de la primera
llamada de reset, antes de cambiar la pantalla; no se usa como impresor general
durante el juego. Se conservan las guardas, los registros y las paradas. La
integración de reset añade 64 bytes de código y ningún BSS.

Se construyó una copia aislada **NOT FOR HARDWARE** que cambia únicamente la
comparación ROM0 esperada de `20000200` a `20000204`. Su BIN es
`acccb3ed8a2e4d972d531aff661389f93de13fa66ba9c9f3146dee8ba866b991`.
Un arranque limpio de 20 s con la BIOS suministrada terminó limpiamente y
produjo estos resultados independientes, incluidos en 19 comprobaciones:

| Observación del control negativo | Resultado |
| --- | --- |
| Informe residente | Fase 255, error `62801`, una llamada, resultado `62801` |
| Memoria de texto VDP2 | `RESET 00062801`, `PNCN0 = c00c`, pantalla habilitada |
| PNG del último fotograma real | Se lee `RESET 00062801` |
| Identidad del residente | Coincide con el KERNEL del fixture |
| Preservación | 24 archivos críticos de B y del árbol normal sin cambios |

El PNG final tiene SHA-256
`cf20ccf2a7fe7713adb99e247af47359007e73359fed304ec944bc24388effd9`.
El capturador genérico había extraído su `frame.png` un segundo antes del final,
cuando todavía se veía cero. Se conservó ese archivo y su recibo; el PNG terminal
se extrajo del último fotograma de la misma película, sin reanudar ni modificar
estados. Evidencia E7.

El fixture inválido queda excluido de entregas MODE/hardware. Esta prueba
verifica que el error temprano se ve en Mednafen; **no demuestra que Saturn
físico arranque ni que el síntoma del usuario sea precisamente `62801`**. Una
diferencia de BIOS sigue siendo una hipótesis hasta observar la máquina.

La instrumentación empieza después de que `jo_core_init` devuelva. Una pantalla
de error o splash del SDK sin el panel nuevo conserva esa distinción; no se
etiqueta como fallo de carga de un payload que todavía no se ha observado.

## 7. Alcance pendiente y siguiente observación del usuario

Las pruebas B ya incluyen la salida del selector tras A y el consumo de A/Right
en dos ventanas de juego, con identidad de disco y avance del bucle comprobados.
Siguen pendientes un partido completo B con cobertura de acciones y contextos,
la latencia de las demás transiciones, la reproducción audiovisual completa y
el Saturn físico. La comparación de un archivo y las ventanas sin CD no
validan esos puntos.

Al entregar el candidato normal identificado, la petición útil al usuario será
breve: si la consola vuelve a
quedarse en el arranque, una **foto completa de la pantalla**, el **modelo/región
de Saturn** y el **método de carga utilizado**. Si aparece el panel, deben verse
STAGE, FLAGS, ERR, RESET y las palabras BIOS; si aparece solo el SDK, hay que
conservar su texto exacto. No se le pide probar el fixture forzado ni se le
presenta el bloqueo físico como resuelto.

## 8. Fuentes primarias del protocolo Sega

Son manuales de Sega conservados en archivos públicos. Las reglas relevantes
no exigen una espera completa de VBlank por cada comando:

- [ST-162-062094, CD Communication Interface User's Manual, §§3.2–3.4](https://antime.kapsi.fi/sega/files/ST-162-062094.pdf): exclusión de interrupciones durante comando/respuesta, límites de emisión, uso de eventos y orden de transferencia. §3.2 establece máximos de 30 comandos por 6,7 ms y 60 por 16,7 ms; prohíbe sondear emitiendo comandos continuamente.
- [Manual Sega, comunicación con el bloque CD, §§3.1–3.4](https://docs.exodusemulator.com/Archives/SSDDV25/segahtml/prgg/sysg/cdif/hon/p03_10.htm): significado y limpieza de HIRQ, CSCT, DRDY y respuestas periódicas. CSCT también puede indicar un sector descartado; no equivale por sí solo a datos disponibles.
- [Manual Sega, §8.2.7, entrada/salida de búfer](https://docs.exodusemulator.com/Archives/SSDDV25/segahtml/prgg/sysg/cdif/hon/p08_17.htm): las funciones GET y GET+DELETE completan EHST después de `CDC_DataEnd`. Esta especificación concreta evita interpretar la tabla genérica de EHST como una espera previa a finalizar la transferencia.

La revisión E3 relaciona estas reglas con el código. Su modelo de registros
pasó **120 comprobaciones sin fallos**, incluidos eventos acumulados, evento
durante la consulta, rechazo, timeout y restauración de SR. Ni ese modelo ni
el código que espera CSCT constituyen una medición física de comandos por
segundo o una garantía de compatibilidad con cada dispositivo.

## 9. Evidencias conservadas y reproducción

Los enlaces siguientes apuntan a copias de los informes compactos en
`docs/evidence/cd_latency_20261129/`. Los JSON conservan sus rutas de captura
originales bajo `/tmp/tecmo-user-bug/` y las identidades concretas de estados,
fuentes, manifiestos y discos; no se reescriben para adaptarlos a otra
compilación. Los binarios y medios se conservan fuera de Git. El PNG terminal
del control negativo se identifica por su SHA-256 y el recibo de extracción,
sin fingir que el medio forma parte de la copia textual del repositorio.

| Ref. | Informe o captura | Uso en este documento |
| --- | --- | --- |
| E1 | [cd_latency_baseline.json](evidence/cd_latency_20261129/cd_latency_baseline.json) | 44 estados históricos v5, orden del bucle, déficits y coste del directorio |
| E2 | [held_match_observations.json](evidence/cd_latency_20261129/held_match_observations.json) | Right/A mantenidos en v5, 12/13 comprobaciones y cadena original de A |
| E3 | [cd_protocol_review.json](evidence/cd_latency_20261129/cd_protocol_review.json) | Revisión del protocolo y 120 comprobaciones del modelo |
| E4 | [cd_directory_cache_host.json](evidence/cd_latency_20261129/cd_directory_cache_host.json) | 35 comprobaciones nuevas y 24 del contrato previo |
| E5 | Diagnósticos de [arranque](evidence/cd_latency_20261129/csct_cache_boot60_diagnostic.json), [crédito/START](evidence/cd_latency_20261129/csct_cache_start_diagnostic.json), [selector](evidence/cd_latency_20261129/csct_cache_selector21_diagnostic.json) y [salida tras A](evidence/cd_latency_20261129/csct_cache_confirm_diagnostic.json) | Arranque y observaciones de selección B; los recibos homónimos conservan las identidades de ejecución |
| E6 | [Diagnóstico Right](evidence/cd_latency_20261129/csct_cache_right_video_diagnostic.json), [aceptación](evidence/cd_latency_20261129/csct_cache_right_acceptance_agent.json), [recibo](evidence/cd_latency_20261129/csct_cache_right_video/run.json) | Navegación B y carga completada; 12 comprobaciones de aceptación |
| E7 | [Verificación](evidence/cd_latency_20261129/fault62801_fresh20/verification.json), [diagnóstico](evidence/cd_latency_20261129/fault62801_fresh20/diagnostic.json), [extracción del PNG terminal](evidence/cd_latency_20261129/fault62801_fresh20/terminal_frame_extraction.json) | Control negativo de reset visible; 19 comprobaciones |
| E8 | [Comparación conjunta](evidence/cd_latency_20261129/controlled_right_latency_comparison.json), [control v5](evidence/cd_latency_20261129/v5_right_single_file_control_diagnostic.json), [aceptación v5](evidence/cd_latency_20261129/v5_right_single_file_acceptance.json), [recibo v5](evidence/cd_latency_20261129/v5_right_single_file_control/run.json) | Comparación cerrada de una sola carga con los mismos equipos |
| E9 | [build_report.json](evidence/cd_latency_20261129/build_b/build_report.json), [payload_manifest.json](evidence/cd_latency_20261129/build_b/payload_manifest.json), [disc_verification.json](evidence/cd_latency_20261129/build_b/disc_verification.json) | Identidad y límites de la compilación normal B |
| E10 | [after_t_clobber_binary_comparison.json](evidence/cd_latency_20261129/after_t_clobber_binary_comparison.json) | Identidad de los cinco ejecutables/payloads tras la declaración del bit T |
| E11 | [csct_cache_gameplay_acceptance.json](evidence/cd_latency_20261129/csct_cache_gameplay_acceptance.json), recibos de [A](evidence/cd_latency_20261129/b_a_held_manual/run.json) y [Right](evidence/cd_latency_20261129/b_right_held_manual/run.json) | Retorno desde el gol, saque con A y rumbo solicitado por Right; 25 comprobaciones |

Las herramientas de inspección se encuentran en
[original_boot/diagnostics](../native_cd_r03/original_boot/diagnostics).
Los estados deben inspeccionarse contra el ELF, BIN y manifiesto de su propia
compilación. El historial conserva por separado los intentos cuyo punto final
seguía dentro de una carga. No se corrigen sus recibos para hacerlos pasar por
otra prueba ni se equipara el tiempo de host a un contador independiente de
fotogramas.
