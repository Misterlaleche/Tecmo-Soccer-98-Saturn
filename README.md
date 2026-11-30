# Tecmo Soccer 98 — Sega Saturn / MODE / CD

Port en desarrollo de **Tecmo World Cup '98 de Sega ST-V a Sega Saturn**, con carga desde CD y dispositivos que presentan una unidad de CD, como MODE. El trabajo ejecuta el programa SH-2 original y adapta sus dependencias del cartucho y del hardware arcade.

## Estado actual — v9.4, recuperación del arranque y cargas

La v9.4 usa **PROGRAM.BIN sin comprimir para el arranque** y mantiene la
compresión sin pérdida de los recursos del juego. Responde al error físico
`CODE 00000022 / STAGE 00000032` comunicado con v9.3 CD/MODE. Las dos imágenes
nuevas han pasado sus pruebas propias en Mednafen; su prueba en la Saturn/MODE
afectada sigue pendiente. La causa física exacta de la lectura incorrecta y
del parpadeo sostenido todavía no está demostrada.

La franja previa al LOADING quedó aislada al encendido prematuro de Jo. El
nuevo encendido se retrasa hasta preparar la imagen y la franja desaparece
en las grabaciones. Sólo se muestra LOADING durante el bootstrap inicial.

| Perfil | BIN SHA-256 | Capturas propias verificadas |
| --- | --- | ---: |
| CD/MODE | `d878419782d9e7825c4d7cfcb44c3ff43be9a65bc13e7e98d2452d3a20f97d92` | 20 |
| SAROO | `8d55d7501aeff13e4cad70b66389bf4ef2cda864f4c82fd7fdb9b9aba6e5e5d4` | 20 |

Ambos BIN miden 16.607.472 bytes y se entregan como `TecmoWorldCup98.bin`
y `TecmoWorldCup98.cue`, en paquetes separados. Pasaron 55 grupos del gate de
host, siete casos de control por perfil y la revisión de 7.968 fotogramas.
Se conservan menú sin monedas, opciones/CRT, pausa, Resume, P2, título y BIOS.

| Intervalo casi negro | v9.3 | v9.4, ambos perfiles |
| --- | ---: | ---: |
| LOADING → Tecmo | 5,422083 s | 4,954950 s |
| Menú → selector | 7,457450 s | 7,123783 s |
| Antes del partido | 6,339667 s | 5,972634 s |

Los negros siguen siendo visibles. El LOADING inicial pasa de 3,169834 a
4,571234 s al recuperar la lectura cruda, por lo que el primer logo de Tecmo
aparece 0,934267 s más tarde en la captura completa. Son medidas de ejecuciones
independientes del emulador, con rivales distintos; no tiempos de hardware ni
un experimento global de entradas idénticas.

[Guía v9.4](docs/CONSOLE_V9_4.md) ·
[Aceptación y evidencia](docs/evidence/console_v9_4_20261130/README.md) ·
[Estado](docs/ESTADO.md) · [Recuperación](docs/RECUPERAR.md)

El checkpoint v9.3 permanece publicado en `feat/console-v9-recovered`, commit
`310cdf023f8d716f3de919aa61691ceacb5b52b1`. Sus pruebas históricas de demo larga
siguen atribuidas a AE/AF; no se trasladan a las imágenes nuevas.

## Historial v9 — carga y controles de consola

V9 incorpora pantallas arcade de carga con progreso, compresión sin pérdida,
caché de tres equipaciones recientes, espera VS reducida y el aviso dorado
**P2 Press Start**. Start pausa el partido; RESUME continúa y RETURN TO TITLE
regresa al título. A+B+C+Start vuelve al título y una segunda pulsación, tras
soltar, abre la BIOS Saturn.

La imagen final **M** está comprobada mediante **20 capturas/estados de
Mednafen**, con controles de uno y dos jugadores y código exacto en memoria.
No necesita expansión de RAM. La prueba física de este BIN exacto sigue
pendiente; las confirmaciones de imágenes anteriores no se trasladan a M.

| Identidad v9 | Valor |
| --- | --- |
| BIN | 16.595.712 bytes |
| SHA-256 | `1b2beab775605147d1bc5f59034cb6f059aaddcf714a0339cfc5f9ffa6d725e8` |
| New Game → selector listo | 533 frames, aproximadamente 8,89 s en esta prueba |
| Confirmar equipo → vista lista | 635 frames, aproximadamente 10,59 s |
| Repetir equipación en caché | 2 frames, aproximadamente 0,03 s, sin lectura de CD |
| Negro residual de inicialización | 7 frames, aproximadamente 0,12 s |

La primera visita a una equipación todavía puede requerir CD. La caché se
usa en selección individual; la simultánea conserva el lector normal.
La reutilización experimental del banco de sonido queda fuera de la imagen.

[Guía de v9](docs/CONSOLE_V9.md) ·
[Aceptación y evidencia](docs/evidence/console_v9_20261130/README.md) ·
[Estado y límites](docs/ESTADO.md)

## Historial v8 — menú de consola sin monedas

V8 adapta el arranque y las opciones al uso de una consola: **Start abre
New Game / Options**, las partidas comienzan sin monedas y el botón L deja de
añadir créditos. Tecmo muestra **PRESS START** y el título conserva
**PRESS START BUTTON** hasta abrir el menú. El texto de créditos desaparece
también durante el juego. El build C conserva la optimización de carga v7.

La implementación actual está comprobada en **Mednafen**. El usuario confirmó
que una entrega anterior ya funcionaba en su Saturn; esa confirmación no se
atribuye a v8. La prueba física de esta imagen sigue pendiente. Este build
completó JPN–KOR 0–3, el cierre y el regreso visible a TRADITION SYSTEM /
EUROPE. START desde el título posterior vuelve a abrir el menú, manteniendo
un único inicio y cero monedas/créditos.

| Identidad v8 comprobada | Valor |
| --- | --- |
| Build | C, congelado con sus propios manifiestos y capturas |
| BIN SHA-256 | `b19bef1cef7dd8ac846a5760d548ab706069908e05d0efd9fb2f58aa17e57e15` |
| Kernel | 9.136 bytes inicializados; fin `0x06003cbc`, 68 bytes libres |
| Módulo de interfaz | 4.996 bytes inicializados; FNV-1a `0779bc58` |

[Evidencia de ejecución v8](docs/evidence/console_v8_20261129/runtime/README.md) ·
[Estado y pendientes](docs/ESTADO.md) ·
[Guía del módulo de consola](native_cd_r03/original_boot/console/README.md) ·
[English overview](docs/README_EN.md)

La entrega v8 está cerrada: ZIP BIN/CUE para MODE y respaldo de evidencias.
Sus [nombres, tamaños y hashes](docs/evidence/console_v8_20261129/release_artifacts.json)
están publicados junto a la comprobación de recuperación en otra carpeta.

### Controles y opciones

| Pantalla | Cruceta | A / Start | B |
| --- | --- | --- | --- |
| New Game / Options | Arriba/abajo selecciona | Abre la opción | Vuelve al aviso del título |
| Options | Arriba/abajo cambia de fila; izquierda/derecha cambia el valor | Avanza un valor o ejecuta la fila | Descarta el borrador |
| CRT Adjust | Centra la imagen horizontal y verticalmente | Acepta el centrado en el borrador | Restaura el centrado existente al entrar |

La pulsación que abre el menú debe soltarse antes de confirmar New Game.
Abrirlo o cancelarlo no registra una partida. Start durante el attract deja
terminar la limpieza de esa escena y abre el menú desde el título.

Options incluye **Difficulty**, **Play Time**, **Extra Time / V-Goal**,
**Penalty Shootout**, **CRT Adjust**, **Default** y **Save & Exit**. Utiliza los
valores y reglas originales: Easy/Normal/Hard/Very Hard, 60/90/120/150 segundos,
V-Goal Off/30/60 y penaltis Off/Sudden Death/5 Kick & SD. CRT permite −16..+16
pasos en cada eje, con referencias de borde y centro.

Los cambios se editan como borrador. **Default** restaura las opciones y el
centrado por defecto; **Save & Exit** escribe y verifica `TWC98OPTION` en la
memoria interna de Saturn antes de aplicar los valores. B descarta los cambios
de Options y restaura el centrado aplicado. Un error permanece visible en el
menú y no se presenta como un guardado correcto. El archivo guarda opciones
y centrado; las puntuaciones y estadísticas del adaptador arcade siguen siendo
volátiles.

### Pruebas v8 verificadas hasta este punto

Se han observado los avisos de Tecmo/título, el menú sin créditos y la edición
de Hard, 120 sec, V-Goal 60 sec, 5 Kick & SD y CRT `(4,-3)`. **Save & Exit**
conserva esos valores y `c_cold_restore24` los recupera desde un arranque nuevo
copiando sólo el BKR interno, sin savestate. También están comprobadas las
cuatro esquinas CRT, la cancelación y la sobrescritura del archivo con Default.
`c_field_controls3` muestra el campo, un inicio P1 y monedas/créditos en cero;
la verificación CRT incluye VDP1, NBG y los parámetros RBG del campo.

En dos carteles representativos —**NEW POWER! / AFRICA** y
**ON THE WAY / ASIA N.AMERICA**— el vídeo real del emulador mide **180 fotogramas
a brillo completo: 3,003 segundos a 59,94 Hz**. Sus esperas pasan de 10 a 184
periodos, incluidos cuatro de fade-in. El contrato cubre 112 carteles, pero
esta medición corresponde a esos dos y excluye las cargas y ambos fades; no
es un cronometraje de Saturn físico. Los recibos y límites están en el
[índice runtime](docs/evidence/console_v8_20261129/runtime/README.md).

### Carga de selección heredada de v7

V8 conserva los lotes de CD de hasta 96 sectores y las pistas de búsqueda de
directorio introducidos en v7. La comparación controlada **de v7** redujo la
transición título → selección de **972 a 794 periodos nativos**: aproximadamente
**16,2 → 13,2 segundos a 60 Hz**, un 18,3 %, con los mismos once archivos y
contenido. La carga sigue siendo síncrona; estas cifras no son una medición
nueva de v8 ni de Saturn físico. La
[optimización v7](docs/OPTIMIZACION_CARGA_SELECCION.md) y sus
[entregables históricos](docs/evidence/title_selection_20261129/release_artifacts.json)
mantienen su identidad propia.

## Historial v6 — incidencia de latencia y candidato B

El registro siguiente corresponde al diagnóstico anterior a la confirmación
del usuario de que su Saturn ya arrancaba. Sus limitaciones y cifras describen
ese checkpoint, no el estado actual v9.3.

**En ese momento el arranque físico y la usabilidad seguían sin validar.** El usuario
había comunicado que Saturn permanecía en la pantalla de Jo Engine y que v5 tardaba
demasiado en las transiciones de Mednafen, con crédito operativo y controles
ordinarios aparentemente sin respuesta. Llegar finalmente a un estado de juego
no acreditaba tiempos de respuesta aceptables. Las pruebas históricas de v5 se
conservan más abajo, con sus propias identidades.

El candidato experimental **B**, identificado para entrega como **v6 CD
Diagnóstico**, cambia el controlador de CD: espera eventos
CSCT para consultar sectores, protege la transacción comando/respuesta y
conserva metadatos validados del directorio. En una comparación controlada de la
misma carga `TEXTM1.DAT`, el déficit entre entradas nativas y vueltas del juego
baja de **104 a 52**, y los comandos de **102 a 51**. Es una reducción del 50 %
en esa operación; no demuestra que todo el juego o el arranque sean dos veces
más rápidos. La [comparación completa](docs/evidence/cd_latency_20261129/controlled_right_latency_comparison.json)
verifica el mismo archivo, equipos, contenido en memoria y paso de navegación.

| Identidad histórica B/v6 | Valor |
| --- | --- |
| BIN B congelado y ejecutado | `fabd1bc77da8c3883618a3815b25e87b80a7ba3e4cbb460dfb060f3df2ed8608` |
| KERNEL B | `1be4fc0dd3259211d282c57aecefce9625766e2dace8bb02ebb42b9cad01170c` |
| Reserva residente | 9.168 bytes inicializados; fin `0x06003cd8`, **40 bytes libres** |
| BIN regenerado, identidad distinta | `375ef20fa7894b8d14eda31b9bf75d1489798de8a20a1b7174632c3345884019` |

La reconstrucción `375…` mantiene los mismos cinco ejecutables/payloads
comprobados, pero cambia la imagen completa y sus metadatos ISO. Los recibos de
B siguen vinculados a `fabd…`. Ningún estado antiguo v5 se atribuye a B ni se
reanuda bajo él.

El arranque B, crédito/START, navegación y salida del selector tras A están
observados. Después de una secuencia original de gol y saque, dos ventanas
cortas verifican A antes del timeout y Right aplicado al rumbo solicitado del
mismo actor humano con posesión. Cada una suma 160 entradas nativas y 160
vueltas del juego, sin lecturas ni comandos CD nuevos: la
[aceptación pasa 25 comprobaciones](docs/evidence/cd_latency_20261129/csct_cache_gameplay_acceptance.json).
Esto no certifica un partido completo, todas las acciones ni la usabilidad
general. El panel nuevo localiza etapas del arranque y fallos tempranos de reset.
Un fixture aislado mostró realmente `RESET 00062801` en Mednafen, con 19
comprobaciones, pero eso **no resolvía por sí solo el fallo de Saturn físico**.

La entrega histórica v6 se llama
`Tecmo_World_Cup_98_V6_MODE_CD_Diagnostico_20261129.zip`; el respaldo de estados
y medios, `Tecmo_World_Cup_98_V6_Evidencia_20261129.tar.xz`. La
[identidad de entrega](docs/evidence/cd_latency_20261129/delivery_candidate.json)
conserva el disco B ejecutado. «v6» identifica la entrega; el informe residente
sigue usando el formato v5/208.

[Incidencia y resultados](docs/INCIDENCIA_CD_Y_ARRANQUE.md) · [Estado y siguiente paso](docs/ESTADO.md) · [Recuperación por identidad](docs/RECUPERAR.md) · [Arquitectura](docs/ARQUITECTURA.md)

## Checkpoint histórico v5 reconstruido

La [ampliación de validación](docs/VALIDACION_SESIONES_Y_P2.md) verifica una
segunda partida P1 y su acumulación de tiempos, además de moneda/START,
selección, derecha y confirmación A de P2. Incluye audio PCM prolongado,
68 métodos nuevos de host aprobados y evidencia de ejecución nueva. Se utiliza
el mismo BIN v5 descrito a continuación.

**La retención A/B/C/START quedó integrada en el candidato reconstruido v5.** El BIN de este checkpoint es `c4127690f727b2f5c946ec4e04c3c1eb669c5a04d96d1237f306542ebf31560f`. KERNEL, TRANSFER y PROGRAM coinciden exactamente con los del primer v5; el disco completo tiene una identidad nueva. Ese perfil usa reporte v5/208, 9.096 bytes de kernel y deja 124 bytes libres.

Un reinicio borró los MCA, BIN y vídeos originales de `run34`–`run48`. Sus informes compactos publicados siguen en Git y conservan el hash anterior, `0ebd82972df54ebcf48a21f9946a4f4a4dd64d8e031abca29f1c68d5bc743906`. Registran las primeras pruebas de A/B/C durante lectura. Los nuevos resultados de la imagen reconstruida se identifican por separado.

### Reconstrucción y verificación histórica v5

El arranque nuevo `run50_fresh`, de 180 segundos, acepta moneda y START: un inicio P1 y cero créditos restantes. Los JSON nuevos acreditan 13 comprobaciones de residente, 13 de RTC y 18 de inicio con cinco expectativas, 66 lecturas, 61 ajustes RTC y 9.624 muestras sin ocupado; el kernel está íntegro y el motor activo, sin error.

Las tres pruebas nuevas de A/B/C durante CD pasan 30 condiciones cada una; A/C confirman antes del timeout y B mantiene el selector abierto. También pasan los tres controles negativos por rechazo esperado. Los informes `rebuilt_verification/` pertenecen al BIN `c412…` y distinguen las capas de entrada decodificadas de la comparación de serialización periférica, sin afirmar neutralidad física. La nueva imagen llega a Japón–Corea; el cierre de P1 y de sesión pasa 20 comprobaciones de integridad y seis expectativas. La continuación final vuelve a la demostración «ENGLAND / SUPER COUNTER PASS», con CREDIT 0, 179 lecturas, 174 ajustes RTC, fase activa y error cero. La atribución detallada de acciones futbolísticas en las nuevas capturas sigue siendo inconclusa.

[Estado y pruebas del candidato](docs/RETENCION_ACCIONES.md) · [Reproducción](docs/RECUPERAR.md) · [Continuidad](docs/ESTADO.md)

En ese checkpoint v5 quedaban pendientes Saturn/MODE físico, respaldo persistente, partido P2 completo/juego simultáneo y cobertura completa de acciones y modos. Las ejecuciones documentadas usan Mednafen, BIOS aportada y cartucho RAM desactivado. Las lecturas anteriores de A del portero y rumbo de campo se recogen como observaciones históricas sin estados conservados en [RETENCION_ACCIONES.md](docs/RETENCION_ACCIONES.md).

## Historial v4 — ciclo completo y audio

**El checkpoint v4 completó el recorrido observado desde el arranque hasta volver a la demostración después del partido.** Su arranque `run26` acepta moneda y START, confirma Brasil con A y alcanza Brasil–Corea. `run28_video` muestra el partido 0–0 con reloj 77; `run30_video` muestra el resultado 0–1. La continuación `run32` conserva **118 lecturas completas, 113 ajustes RTC, los 9.060 bytes inicializados del kernel intactos y cero errores o trampas**. Los efectos de cierre de P1 y de sesión pasan 20 comprobaciones de integridad, seis expectativas específicas y otras 23 comprobaciones independientes de bytes. Después, `run33_video` muestra el campo de demostración con **INSERT COIN(S), CREDIT 0**, 138 lecturas y 133 ajustes, sin error.

Para incorporar el servicio completo `0x688`, la inicialización de un solo uso se ejecuta desde una zona temporal de 536 bytes. Un trampolín residente de 12 bytes conserva la entrada. Esto recupera 440 bytes; el perfil completo termina en `0x06003c60` y deja **160 bytes libres** antes de la ventana privada. Las fronteras de BIOS, programa y servicios privados permanecen iguales. El servicio soporta `00/01/10/11/20/21`; la ejecución de cierre acreditada hasta aquí corresponde a P1 y sesión, no a P2.

**También se ha capturado PCM real del emulador:** `run28_audio` contiene 72.102 muestras por canal, a 44.100 Hz y dos canales, durante 1,635 segundos. La señal varía y la continuidad del estado está verificada. No se ha evaluado todavía si la música, las voces o los efectos coinciden con el juego de referencia.

El checkpoint anterior Japón–Escocia ya verificó movimiento y una acción de P1, además de navegación y confirmación de equipo. La corrección del orden de muestreo antes de INTBACK y la retención de START siguen activas. A/B/C aún no estaba integrado en ese checkpoint v4; sí lo está en el candidato v5 descrito arriba. Las pruebas usan Mednafen y BIOS retail, sin cartucho de expansión; Saturn/MODE físico, persistencia del respaldo y la cobertura completa de controles/modos siguen pendientes.

[English overview](docs/README_EN.md) · [Reconstruir el entorno](docs/RECUPERAR.md) · [Estado y siguiente paso](docs/ESTADO.md) · [Cierre, arranque temporal y audio](docs/CIERRE_Y_AUDIO.md) · [Arquitectura](docs/ARQUITECTURA.md)

## Resultados históricos por checkpoint

Esta tabla conserva los resultados de cada imagen. Sus estados y conclusiones
de controles pertenecen al checkpoint indicado; no se trasladan a B, v7 o v8.

| Área | Resultado comprobado | Evidencia |
|---|---|---|
| ROM completa | Cinco chips, 17 MiB, verificados; la entrada antigua truncada quedó sustituida | `intake_r02/chip_verification.json` |
| Recursos | 234 archivos delimitados; tres recursos protegidos decodificados y verificados | `docs/evidence/export_manifest.json` |
| Gráficos | Logo y título mediante importadores SH-2 originales; texturas y paleta comprobadas en RAM de vídeo | `native_cd_r03/runtime/evidence/run02/` |
| Lectura CD directa | 315.936 bytes de `TITLE_W.BIN` leídos y comparados, con guardas de memoria | `native_cd_r03/direct_cd_probe/evidence/run01/` |
| Arranque original | Programa de 992 KiB copiado; reset adaptado completado; BIOS retail conservada antes de la entrada | `native_cd_r03/original_boot/evidence/run02/` |
| Entrada nativa | Nueve ticks de `0x610`, seis muestras de mando y tres esperas por SMPC ocupado, sin errores | `native_cd_r03/original_boot/evidence/run03/` |
| Respaldo | Adaptador acotado `0x63c/0x644/0x674`, con 991 comprobaciones de host y ejecución original posterior | `native_cd_r03/boot_analysis/native_backup/`, `original_boot/run04` |
| Carga original | Siete lecturas completas, incluidas `TECMO.DAT` y `TITLE_W.BIN`; carga posterior en curso | `native_cd_r03/original_boot/evidence/run05/` |
| Diagnóstico del borrado | Parada antes del callback destructivo: 24 cargas, segundos guardados `45` frente a `22`; código y kernel intactos | `original_boot/evidence/run08/` |
| Continuidad durante CD | 38 cargas y 33 ajustes comprobados tras 110 s; guarda original presente, sin error ni trampa | `original_boot/evidence/run09/` |
| Moneda real | L pulsado y soltado mediante SDL: una moneda procesada, un crédito disponible, mando final neutro | `original_boot/evidence/run09_controls/`, `boot_analysis/input_injection/` |
| Presentación original | 72 lecturas completadas; trofeo/París con PRESS START BUTTON y CREDIT 1 en vídeo verificado | `original_boot/evidence/run12_start/` |
| Inicio aceptado | Arranque nuevo: moneda 1, inicio P1 1, crédito 0, selección P1; siguiente llamada `0x688/0x00` | `original_boot/evidence/run13/`, `boot_analysis/input_injection/runtime_run13_start_acceptance.json` |
| Tiempo e inicio de selección | `0x688/0x00/0x10` ejecutados, 68 lecturas y motor activo; vídeo de TEAM SELECT | `original_boot/evidence/run14/`, `original_boot/evidence/run14_video/`, `boot_analysis/native_backup/timing_begin/` |
| Muestreo continuo de mando | 9.631 muestras / 9.631 interrupciones y cero ocupado en un arranque nuevo; bloque ejecutado cotejado con el disco | `boot_analysis/input_injection/runtime_run16_sampling_comparison.json` |
| Equipo y confirmación | Derecha cambia equipo 0→1; A sale del menú con contador 8, antes del timeout | `boot_analysis/input_injection/runtime_run16_right_verification.json`, `runtime_run17_team_confirmation.json` |
| Primer partido original | JPN–SCO, 0–0, reloj 77; 93 cargas terminadas y residente intacto | `original_boot/evidence/run20_video/` |
| Movimiento dentro del partido | Derecha cambia el objetivo y la orientación al valor exacto de la tabla original; actor humano vinculado a P1 | `boot_analysis/input_injection/runtime_run21_match_direction.json` |
| Acción dentro del partido | A entra en la rutina original con selector 1, actor 3 y cadena de llamada humana verificadas | `boot_analysis/input_injection/runtime_run21_action_a_verification.json` |
| Arranque temporal | Inicialización de 452 bytes fuera del residente, trampolín de 12 bytes; TRANSFER de 536 bytes y 160 bytes libres | `original_boot/prototypes/boot_transfer/` |
| Servicio de tiempo completo | `00/01/10/11/20/21` enlazados; 26 comprobaciones independientes de integración y 128 casos del wrapper | `boot_analysis/rtc_guard/transient_full_integration_review.json`, `timing_full_wrapper_integrated_review.json` |
| Nuevo partido original | Arranque nuevo, Brasil confirmado con A; BRA–KOR y resultado 0–1 en vídeo | `original_boot/evidence/run26_confirm_a/`, `run28_video/`, `run30_video/` |
| Cierre de P1 y sesión | Duraciones 21.180 / 21.186; 118 lecturas, kernel intacto, motor activo | `original_boot/evidence/run32/full_timing_close.json` |
| Retorno posterior al cierre | Campo de demostración con INSERT COIN(S), CREDIT 0; 138 lecturas y 133 ajustes | `original_boot/evidence/run33_video/` |
| Audio capturado | PCM16 de dos canales, 44.100 Hz, 72.102 muestras por canal, señal variable | `original_boot/evidence/run28_audio/run.json` |

Cada informe distingue análisis estático, pruebas de host, compilación y ejecución real del binario SH-2. La pantalla de título del proyecto gráfico es una prueba de carga y dibujo; el recorrido del motor original se registra por separado.

## Empezar

Para comprobar la integridad del código y los contratos de host, basta con Python 3.10 o posterior y un compilador C:

```sh
python3 tools/check_sources.py
```

Para reconstruir los discos, sigue [RECUPERAR.md](docs/RECUPERAR.md). El repositorio incluye scripts que validan tus archivos, preparan el SDK y extraen los recursos necesarios. Las ROM, BIOS, el SDK distribuido y los discos que contienen recursos del juego son entradas o salidas locales y están excluidos de Git.

## Organización

| Directorio | Contenido |
|---|---|
| `native_cd_r03/original_boot/` | Lanzador del programa original, kernel residente, parches comprobados y servicios nativos |
| `native_cd_r03/original_boot/console/` | Menú, opciones, carga v9, pausa, centrado CRT y contratos de parches |
| `native_cd_r03/runtime/` | Prueba gráfica con los importadores SH-2 originales |
| `native_cd_r03/asset_tools/` | Extracción, descifrado, lector de CD y contratos de servicios |
| `native_cd_r03/boot_analysis/` | Ingeniería inversa, reset, entrada, tablas, sonido y respaldo |
| `cd_environment/` | Preparación del SDK, compilación, creación del CD y lectura de estados |
| `intake_r02/`, `cd_analysis/` | Validación de archivos, análisis del truncado, catálogo y ABI de lectura |
| `research_hw/`, `research_prior/` | Procedencia, referencias y herramientas de análisis |
| `native_probe/`, `validation_r00/`, `docs/history/` | Primeras pruebas e historial conservado |
| `tools/`, `docs/` | Preparación de un checkout, verificación, estado y recuperación |

## Continuar el port

Lee primero [ESTADO.md](docs/ESTADO.md). La siguiente integración debe partir del último estado observado, mantener los límites de memoria y conservar el disco y los manifiestos de cada ejecución antes de reconstruir. Los servicios todavía no implementados terminan en una trampa registrada para identificar la dependencia real.

La documentación de las revisiones antiguas se conserva como historial. El estado actual y sus enlaces a evidencia están en `docs/ESTADO.md`; un README antiguo puede describir una limitación ya resuelta.

## Procedencia

Se conservan las licencias y los avisos de los componentes de MAME, Jo Engine, SAROO-STV y del proyecto de referencia de recompilación. Consulta [THIRD_PARTY.md](THIRD_PARTY.md). Este repositorio no contiene una licencia general que sustituya las condiciones de esos componentes o de los datos del juego.
