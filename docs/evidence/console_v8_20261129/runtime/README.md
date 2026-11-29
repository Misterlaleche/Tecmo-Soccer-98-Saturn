# V8 consola: ejecución, controles y persistencia

Esta entrega elimina monedas y créditos, añade **New Game / Options** al
título y aplica las opciones originales del juego y el centrado CRT. Conserva
la optimización de CD de v7. La evidencia de esta página corresponde al
**build C exacto**; no reasigna estados de las imágenes anteriores.

## Identidad y alcance

| Elemento | Identidad |
| --- | --- |
| BIN ejecutado y entregado | `b19bef1cef7dd8ac846a5760d548ab706069908e05d0efd9fb2f58aa17e57e15` |
| CUE | `a963ecf449a707428122f1b2d06917b37334f1f523c2512b2da5b508b61424c8` |
| Overlay `CONSOLE.BIN` | 4.996 bytes; SHA-256 `cf28baf0206db92d743360baac6c450e3a3f5459f007523ce3a5480b5f112d24`; FNV-1a32 `0779bc58` |
| BIOS usada | `96e106f740ab448cf89f0dd49dfbac7fe5391cb6bd6e14ad5e3061c13330266f` |
| Programa original World Cup | `01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c` |
| Emulador | Mednafen 1.32.1; región NA; sin cartucho de expansión |

Las entradas proceden de eventos SDL consumidos por la ruta normal de mando.
No se modificó RAM para seleccionar equipos, ajustar opciones o finalizar el
partido. Los recibos conservan horarios de entrada, hashes del disco, BIOS,
MCA y sus antecesores. El [índice de capturas](capture_index.json) distingue
**49 estados distintos: 47 capturas válidas y dos intentos excluidos** de las
conclusiones. Cada captura válida supera los 15 controles de integridad del
inspector independiente y el contraste adicional de continuidad e inputs.

La confirmación del usuario de funcionamiento en Saturn física corresponde a
una entrega anterior. **V8 se ha probado aquí en emulador**. La persistencia
y el centrado necesitan su propia comprobación en la consola del usuario.
Las capturas de esta validación tienen el sonido desactivado; no constituyen
una nueva evaluación de música, voces o efectos.

## Resultado funcional observado

| Recorrido | Evidencia |
| --- | --- |
| Arranque nuevo, Tecmo y título | `c_cold24` y sus continuaciones; `c_tecmo_prompt2` muestra PRESS START; el frame 131 de `c_title_ready4` muestra el título con PRESS START BUTTON en su fase encendida |
| START abre el menú | `c_tecmo_start3` → `c_menu3`: New Game / Options visibles; cero inicios de partida |
| Menú de opciones | `c_options3`: las cuatro opciones originales y CRT Adjust / Default / Save & Exit |
| Edición y centrado | `c_crt_zero4` → `c_custom_options4`: Hard, 120, 60, 5 Kick & SD; ajuste +4/−3 aceptado como borrador |
| Guardado real | `c_saved3`: Settings saved, una escritura verificada y configuración aplicada al motor original |
| Restauración tras apagar | `c_cold_restore24`: arranque nuevo copiando exclusivamente el BKR; carga Hard / 120 / 60 / 5 Kick & SD y CRT +4/−3, sin cargar MCA |
| New Game y selección | `c_newgame16` → `c_selector_right2`: un inicio P1, selección de Japón y cero monedas/créditos |
| Entrada al campo y progreso | `c_field_controls3` y `c_midgame2`: JPN–KOR, reloj 120 → 101 y marcador 0–0 → 0–1; sin Credits |
| Fin de partido y retorno | `c_match_end3`, `c_result3` y `c_return20`: 0–3, LOSS TIME, cuenta atrás CONTINUE y devolución del controlador original; `scene_returns` pasa a 1 sin otro New Game |
| Regreso visible después del cierre | `c_postmatch_attract5` muestra TRADITION SYSTEM / EUROPE / PRESS START. La rama `c_closed_title_start3` muestra New Game / Options después de pulsar START desde el título visible, manteniendo un solo inicio |
| Attract y START | `attract_validation/c_cards5` y `c_cards5_b`: dos carteles de 180 frames legibles; START vuelve al menú sin registrar una partida |

Se mantuvieron a cero los contadores de monedas, créditos concedidos, saldo
y resto, incluso al pulsar el antiguo botón L durante el partido. Los
inicios reales se cuentan por separado: entrar en Options o abrir el menú
no consume ni simula monedas. El mensaje PRESS START BUTTON del campo sirve
para la entrada del segundo jugador; no es un contador de créditos.

La transición directa `c_result3` → `c_return20` conserva marcas de inicio
1.710 y pasa de duraciones cero a 19.878 ticks P1 y 19.881 de sesión/global.
Los relojes capturados delimitan 20.778..21.969. Los cierres inferidos a partir
de las marcas y duraciones son 21.588 y 21.591; no son una traza directa de
las llamadas. La demostración posterior conserva el cierre y los contadores.
`c_return_visible3` termina negro durante una carga; la evidencia visible de
regreso son las capturas posteriores indicadas arriba, no el nombre de la
carpeta. De igual modo, `c_return_menu5` termina en el título: la pulsación que
abre realmente el menú es la de `c_closed_title_start3` desde ese título visible.

## Opciones y guardado

Los valores se obtuvieron de las tablas y del inicializador originales, con
guardas sobre el EPR World Cup. No se sustituyen por variables decorativas:
Save & Exit publica la configuración y ejecuta el inicializador original
después de verificar el guardado.

| Opción | Valores | Valor original |
| --- | --- | --- |
| Difficulty | Easy / Normal / Hard / Very Hard | Normal |
| Play Time | 60 / 90 / 120 / 150 sec | 90 sec |
| Extra Time / V-Goal | Off / 30 / 60 sec | 30 sec |
| Penalty Shootout | Off / Sudden Death / 5 Kick & SD | Sudden Death |
| CRT horizontal / vertical | −16 a +16 pasos por eje | 0 / 0 |

Options mantiene un borrador. B lo descarta y restaura el centrado aplicado.
Default recupera los valores originales en ese borrador. En CRT, A/START
acepta el ajuste para el borrador y B restaura los valores de entrada a esa
pantalla. La persistencia ocurre únicamente con Save & Exit.

El archivo propio `TWC98OPTION` usa un paquete de 20 bytes con versión,
ocho valores, dos coordenadas y **FNV-1a32**. No es CRC. El controlador opera
sobre memoria interna y no formatea ni borra otros archivos. Un archivo
existente solo se sobrescribe después de validar su identidad y contenido.
El camino de éxito incluye escritura, verificación BIOS, lectura y comparación.

En `c_saved3` se observó el paquete
`5457434f010804fd02020101020200006098f352`. El posterior arranque frío conserva
la configuración y el centrado, con `load_status=0`, `save_writes=0` y
`module_loads=1`. No se heredaron estado MCA, configuración del emulador ni
reloj del proceso anterior: se copió únicamente un BKR de 32.768 bytes.

La prueba independiente de Default → Save & Exit sobre el archivo existente
pasó: una sola entrada TWC98OPTION y diez bytes cambiados exclusivamente
dentro del paquete de veinte. Fuera de él, el BKR permaneció idéntico.
Las pruebas de host cubren memoria llena, errores de escritura/verificación,
archivo ajeno o corrupto, timeouts y cancelaciones. No se convierten esos
modelos de error en una afirmación de prueba física de memoria llena.

## CRT: pantalla de ajuste y partido

La pantalla ofrece marco y cruz. El desplazamiento se calcula siempre desde
las sombras originales, para evitar acumular el ajuste en cada frame. Se
aplica a comandos VDP1, NBG, ventanas y tablas de rotación del campo RBG.

Las cuatro esquinas `(±16, ±16)` se probaron con entrada normal y unos 290
frames por ejecución. Orígenes, ventanas y scroll coincidieron con el ajuste;
las sombras completas de registros permanecieron intactas. La cancelación
en CRT y después en Options restituyó los valores anteriores sin escribir.

Durante el partido, el ajuste persistido `(+4, −3)` produjo un origen VDP1
`352,224 → 360,218`. NBG y ambas tablas RBG conservaron el mismo desplazamiento
de imagen. El análisis compara los valores publicados con sus sombras y
ecuaciones, con RBG activo; no es una comparación píxel a píxel entre dos
simulaciones idénticas. El recorte físico de pantalla se conserva.

Los extremos se comprobaron visualmente en la pantalla de ajuste; el campo
se comprobó a +4/−3. No se afirma cobertura visual de cada escena a cada
desplazamiento ni de efectos con ventanas de línea que estas capturas no usan.

## Duración del attract

Los 112 operandos de espera están protegidos por bytes originales y se
comprobaron en los estados reales. La espera tiene en cuenta el tiempo de
fundido para conservar **180 periodos a brillo pleno**.

| Cartel grabado | Fotogramas a brillo pleno, ambos incluidos | Duración a 60000/1001 Hz |
| --- | --- | --- |
| NEW POWER! / AFRICA | 62–241 de `c_cards5/capture.mp4` | 180 frames, 3,003 s |
| ON THE WAY / ASIA N.AMERICA | 33–212 de `c_cards5_b/capture.mp4` | 180 frames, 3,003 s |

La medición procede de los vídeos, no del tiempo solicitado al capturador.
No incluye carga ni fundidos. La verificación de las 112 esperas es estática
y sobre memoria capturada; solo estos dos carteles tienen una medida visual
completa. El pequeño PRESS START conserva la posición original del aviso y
se superpone parcialmente a las letras grandes inferiores de esas tarjetas.

START durante el primer cartel conduce al título y al menú. El estado final
conserva `new_games=0`, `starts=[0,0]`, `selected_players=0` y cero créditos.

## Memoria, revisión y reproducción

El [cierre independiente](cycle/close_report.json) pasa 321 condiciones sobre
siete estados, con un [control invertido rechazado](cycle/negative_reversed_report.json).
Su [receta](cycle/README.md) explica cómo repetirlo sin alterar las capturas.
La [suite completa de host](host/source_gate.json) pasa los 26 grupos. Durante
el gate se corrigió una incompatibilidad del inspector con manifiestos
históricos sin el campo opcional `kind`; la corrección conserva las
comparaciones completas de bytes y no altera la imagen Saturn. Los doce
tests de perfiles y las 47 capturas C volvieron a pasar con ese inspector.
El [recibo de la corrección](host/historical_manifest_compatibility.json)
conserva las identidades anterior y posterior; no se reescribieron las huellas
de la auditoría estática anterior. Los 96 archivos del snapshot de compilación
siguen coincidiendo con el código que produjo C.

El kernel ocupa 9.136 bytes inicializados y termina, incluido su estado, en
`0x06003cbc`: quedan 68 bytes antes del límite `0x06003d00`. El código auxiliar
reutiliza el poll antiguo y el residente CRT reutiliza los renderizadores de
créditos. El estado de consola ocupa 64 bytes en `0x06009480`.
El overlay temporal sale antes de que las cargas del juego reutilicen low RAM.
Véanse el [informe estático](../static/STATIC_AUDIT.md), la
[arquitectura](../../../ARQUITECTURA.md) y el
[README del módulo](../../../../native_cd_r03/original_boot/console/README.md).

La revisión encontró y corrigió en el candidato A una expectativa equivocada
sobre la tabla BIOS BUP: la tabla vive en WORK, mientras sus funciones viven
en LIB. El build C corrige esa comprobación. A y B no se entregan como imagen
MODE y sus estados no se usan para demostrar el comportamiento de C.

El respaldo conserva el disco exacto, estado de cada captura, configuración,
eventos, vídeos y verificaciones. Las fuentes y los verificadores se recuperan
del commit Git fijado en `MANIFEST.json` y `RECUPERAR.txt`, sin duplicar el
repositorio dentro del respaldo binario. `source_snapshot.json` permite
contrastar los 96 archivos que produjeron C con ese checkout. Para comprobar
una extracción en otra ruta sin ejecutar el emulador ni modificar la evidencia,
usa un checkout limpio del commit indicado:

```sh
python3 RUTA_REPO/docs/evidence/console_v8_20261129/reverify_archive.py \
  RUTA_EXTRAIDA --repo RUTA_REPO --output NUEVO_INFORME.json
```

Para los contratos de host, desde el checkout de fuentes:

```sh
python3 tools/check_sources.py
```

Los dos intentos excluidos se conservan identificados: `c_boot_continue8` no
superó la heurística de continuidad de su capturador; `crt_validation/c_pp5`
usó dos timestamps iguales y el inyector rechazó sus eventos. Los cuatro
extremos válidos posteriores usaron timestamps escalonados. Ninguno de esos
intentos se cuenta como prueba funcional aprobada.
