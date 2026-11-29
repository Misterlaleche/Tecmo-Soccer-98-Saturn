# Candidato v5: A/B/C durante cargas de CD

## Identidad y conservación de la evidencia

El candidato actual fue reconstruido después de un reinicio que borró los
archivos temporales: los MCA, BIN y vídeos originales v5 de `run34`–`run48`
ya no están disponibles. Git conserva las fuentes y los informes compactos
publicados en `native_cd_r03/original_boot/action_edges/evidence/`.
Estos informes siguen identificando el primer BIN; no son capturas nuevas.

La reconstrucción conserva exactamente KERNEL, TRANSFER y PROGRAM, pero
el BIN completo tiene otro hash. El registro local
`action_v5_rebuild_identity.json` acredita esa comparación. Las fuentes
están publicadas en `checkpoint/action-edge-v5-20261129`, commit
`1f466b1fed141b023e6e90802c8b564736d49f1c`, con el mismo árbol que el commit
local `866f81b5da304bb39b11beee129f9a283fdcc399`.

## Qué cambia

La imagen nueva integra la retención de A/B/C/START de P1/P2 hasta el siguiente
snapshot original del mando. Resuelve el caso observado de una pulsación breve
de A recibida por el publicador nativo mientras una lectura síncrona impedía
que el bucle principal la consumiera. El productor conserva el flanco y el
epílogo original lo entrega una vez después de la carga.

Se selecciona mediante `--action-edge-latch`, que exige `--start-edge-latch`.
El perfil anterior sigue disponible. La palabra pendiente continúa en
`report+68`, pero v5 usa formato de juego `0x0f000f00` y v4 mantiene `0x30`.
Los inspectores rechazan una mezcla de perfiles; en fase terminal R0/R1
siguen siendo registros atrapados. El informe conserva 208 bytes.

| Artefacto / alcance | SHA-256 |
|---|---|
| BIN reconstruido actual | `c4127690f727b2f5c946ec4e04c3c1eb669c5a04d96d1237f306542ebf31560f` |
| BIN de la primera ejecución v5, perdido | `0ebd82972df54ebcf48a21f9946a4f4a4dd64d8e031abca29f1c68d5bc743906` |
| KERNEL | `6c20d3bdeef7bb865e10b86cb435d9c4754b208ba1e42d2038ceb5cd6be6ef90` |
| TRANSFER | `5cb254e9706bd8c656b71f227ac22d11f9691098a057e8a23bddb88048fcabc0` |
| PROGRAM | `0e45c9a3d7625f2ed141bb1891fe105eb1dc48bac8685cf1a0b655c2d0546bb4` |

El kernel inicializado mide 9.096 bytes y la asignación total termina en
`0x06003c84`: quedan 124 bytes antes de la ventana privada. No se añade BSS.
La imagen conserva 62 parches y 234 recursos. La revisión independiente del
ELF y los payloads pasa 25 condiciones de exportación, ABI, SR/PR/GBR, tail,
entrada v5, límites y compatibilidad anterior. La preparación rechaza un
objeto START etiquetado como acciones y el caso inverso. Diez comprobaciones
del perfil enlazado incluyen corrupción local de los literales esperados;
esas copias nunca se escriben en la imagen ni se ejecutan.

Con la opción nueva desactivada, la comparación registrada de
KERNEL/TRANSFER/PROGRAM coincide byte a byte con los tres hashes del
checkpoint v4. Ese checkpoint tiene su propio archivo preservado, descrito
en [ESTADO.md](ESTADO.md). La igualdad de payloads no exige igualdad del ISO,
que contiene fechas, ni convierte estados de otra imagen en evidencia nueva.

## Prueba histórica del problema original

Esta sección describe exclusivamente el primer BIN `0ebd…`. Los resultados
compactos se conservan; los MCA y vídeos usados para obtenerlos se perdieron
en el reinicio. Los nombres de ejecución siguientes no deben confundirse
con las nuevas carpetas homónimas bajo `rebuilt/`.

`run34_fresh` es un arranque nuevo de v5, con BIOS suministrada, región emulada
NA y cartucho `none`. Acepta una moneda y un START P1: un crédito concedido,
un inicio, cero créditos restantes. El verificador de inicio pasa 18
comprobaciones. `run34_menu` muestra Brasil y contador 09.

Derecha cambia Brasil por Japón. `run35_right_load` conserva el selector sin
confirmar, contador 8 y lectura `TEXHM1.DAT` activa. Desde ese mismo estado
se bifurcan tres pruebas independientes, siempre por eventos normales de
teclado SDL convertidos por Mednafen a mando Saturn, sin escribir RAM.

| Botón | Captura durante lectura, ya liberado | Continuación neutral | Resultado |
|---|---|---|---|
| A | `run36_a_pending`, pendiente `04000000` | `run37_a_delivery` | Confirma Japón; contador 8 |
| B | `run38_b_pending`, pendiente `01000000` | `run39_b_delivery` | Reconoce el pendiente y sigue sin confirmar |
| C | `run40_c_pending`, pendiente `02000000` | `run41_c_delivery` | Confirma Japón; contador 8 |

Los tres informes registraron 30 condiciones aprobadas cada uno en
`verify_cd_delivery.py`.
Registran los dos enlaces de reanudación, hashes de MCA/recibos/disco/kernel,
configuración de botones, liberación de eventos y capas de entrada,
programa original, cola exacta, reconocimiento, temporizador positivo y
crédito inalterado. La comprobación revisada de las capas se describe en la
sección de reconstrucción; no se afirma neutralidad física. A/C
alcanzan la espera original `06051c14` con R11=0; B conserva `06051bb8` y
R11=-1, coherente con la máscara original de confirmación `0e00`.

Solicitar B sobre la evidencia A, invertir la cadena o usar el estado pendiente
como final produce rechazo. El verificador histórico de confirmación con el
menú libre permanece intacto.

Los intervalos totales son 165/162/169 frames. Bajo la identidad comprobada
del selector y sus instrucciones, los tres reconstruyen 149 frames ajenos
al timer o a la espera posterior. **Es una inferencia condicionada, no una
traza de CD por frame.** La evidencia directa es el flanco liberado aún
pendiente durante la lectura y su reconocimiento posterior con contador 8.

### Observaciones históricas del partido, sin estados conservados

Antes del reinicio se leyó `run43_match_a` frente a una rama neutral del
mismo portero. A dejó comando original 4 y temporizador positivo, con la
pila dentro de `0602e9c4`; neutral conservó comando 0. La fuente distingue
ese comando del 3 usado por vencimiento. En `run46_match_right`, el actor
humano mostró rumbo `4000`, salida exacta de la tabla original para derecha,
frente a `e4df` neutral. Las ramas acababan en distintos frames y no se
atribuyó distancia al botón.

El guardado final de esa revisión no llegó a confirmarse. Estas son notas
históricas de lecturas completadas, **sin un informe de 30 gates aprobado
ni MCA disponibles para revalidarlas**. No asignan una acción de pase/tiro;
la ruta del portero lee entrada mantenida y tampoco prueba por sí sola la
retención durante CD.

## Reconstrucción y verificación nueva

`run50_fresh` es un arranque nuevo de 180 segundos del BIN `c412…`, con
salida 0 y entradas sin cambios. Sus JSON registran 13 comprobaciones de
residente, 13 de RTC y 18 de inicio con cinco expectativas. El estado nuevo
`8930048989d15e49586b120ed107194822382a9503d75fd36be05fdfccf56217`
conserva los 9.096 bytes de kernel, fase activa y error 0: 66 lecturas,
61 ajustes RTC y 9.624 muestras en 9.624 frames, sin ocupado. La moneda y
START se aceptaron: un crédito concedido, un inicio P1, cero créditos finales.

Los informes consultados son `run50_fresh/run.json`,
`run50_fresh/independent_validation.json`,
`run50_fresh/rtc_progress_verification.json` y `run50_start_check.json`, bajo
`/dev/shm/tecmo_action_edges_evidence/`. Las continuaciones nuevas se guardan
en `rebuilt/`. La identidad nueva acompaña cada recibo y MCA.

La repetición de entrega durante CD está aprobada en
`rebuilt_verification/A.json`, `B.json` y `C.json`: 30 comprobaciones cada
una, sobre el BIN `c412…`. A/C alcanzan la confirmación original con
temporizador positivo; B reconoce su pendiente sin confirmar. El resumen
`rebuilt_verification/verification.json` pasa los seis casos: las tres
positivas y los rechazos esperados de botón incorrecto, cadena invertida y
estado pendiente usado como entrega. El verificador usado tiene SHA-256
`c5cb8df4c76c80b5722b884bd675cbe198ae13a559703e6fd22b83a636c92886`.

Su gate de liberación comprueba neutralidad en las capas nativa, privada y
SGL. También exige observar las serializaciones de ambos puertos periféricos
y que coincidan entre las capturas pertinentes; **no las interpreta como
neutralidad física** (`peripheral_neutral: null`). Los intervalos de las
nuevas ramas son 167/168/164 frames; el componente no explicado por timer o
espera se reconstruye en 151 bajo las condiciones del selector. Tampoco es
una traza de CD por frame. El recorrido de partido y el cierre de esta
imagen se describen a continuación.

### Partido, controles y cierre de la imagen reconstruida

`rebuilt/run42_match_video` muestra Japón–Corea, 0–0 y reloj 78. La
continuación directa `run46_match_right` → `run48_match_end` pasa **20
comprobaciones de integridad y seis expectativas de cierre**: las duraciones
anteriores eran cero; P1 acumula 18.375 ticks y la sesión 18.381. El estado
final conserva 102 lecturas, 97 ajustes RTC, los 9.096 bytes inicializados
del kernel y cero errores. Los relojes de cierre 25.950/25.956 son
reconstrucciones condicionadas; el reloj final observado es 26.154.

La revisión separada de seis capturas de controles pasa 19 condiciones de
integridad, pero la **atribución de una acción futbolística o un rumbo
concreto resulta inconclusa**: el actor inicial y el instante final ya no
reproducen los testigos de la prueba anterior. Los eventos sí se enviaron
y la lógica avanzó; las diferencias de los estados finales no se convierten
en una prueba de éxito ni de fallo del mando. Esto no altera los tres
resultados aprobados de retención A/B/C durante CD.

Los informes nuevos están en
[`action_edges/evidence/rebuilt`](../native_cd_r03/original_boot/action_edges/evidence/rebuilt/),
incluidos `rebuilt_full_timing_close.json` y `rebuilt_controls_review.json`.


La continuación final `run53_visible_video` muestra **ENGLAND / SUPER
COUNTER PASS / CREDIT 0** después del cierre. Conserva 179 lecturas,
174 ajustes RTC, fase 5, residente íntegro y error 0. Las capturas negras
intermedias coincidían con cargas y fundidos del guion original; se conserva
la revisión de ese guion y la salida visible, sin aplicar un parche al juego.
`post_session_fade_review.json` pasa 63 condiciones de lectura, identidad,
fuente y continuidad sobre seis MCA; el lector temporal incorrecto queda
expresamente excluido de esa prueba.
La lectura temporal de fade con anchura y offsets incorrectos está marcada
`diagnostic_valid: false` y no se usa como prueba de visibilidad.

El [índice de las 32 capturas nuevas](evidence/action_v5_rebuilt_run_index.json)
vincula recibos, MCA, disco y medios; sus binarios se entregan en el
checkpoint privado de esta imagen.

## Pruebas de fuentes

El contrato de acciones utiliza el publicador nativo real y pasa 7.155
aserciones en 268 casos: todas las combinaciones de ambos jugadores,
120 ticks sin snapshot, pulsaciones mantenidas, duplicados SGL retrasados,
bits ajenos, coalescencia y restauración del SR. La producción anterior
START-only falla el mismo contrato.

Las pruebas del parser pasan 12 métodos, con MCA sintéticos completos y los
lectores reales, más lectura de estados reales v4/v5. Las opciones de build
pasan 13 métodos. La protección de las capturas y la delimitación de la
neutralidad añaden 12 pruebas; los destinos de informes deben ser nuevos y
quedar fuera de todas las capturas. `tools/check_sources.py` incluye estos contratos junto
a los anteriores; no necesita ROM, BIOS, SDK ni emulador para esa parte.

## Reproducción

```sh
python3 native_cd_r03/original_boot/build_original.py \
  --retail-handoff --game-adapters --native-input --native-backup \
  --region-word 0x4000 --rtc-guard-trace --rtc-io-rebase \
  --start-edge-latch --action-edge-latch --timing-full \
  --transient-boot --input-before-intback

python3 native_cd_r03/original_boot/action_edges/verify_native_profile.py \
  --output local_validation.json

python3 native_cd_r03/original_boot/action_edges/test_cd_delivery.py \
  --evidence /ruta/al/checkpoint/evidence \
  --boot native_cd_r03/original_boot \
  --epr intake_r02/recovered/epr20819.24 \
  --output-dir /ruta/nueva/resultados
```

La última orden necesita un conjunto completo de BIN, estados y recibos de
la misma ejecución. Los informes históricos solos no permiten repetirla;
los MCA de la primera serie v5 se perdieron. Para el reconstruido se usan
las nuevas capturas bajo `rebuilt/`. Recompilar puede cambiar fechas del
disco. No reanudar estados v4 con v5 ni mezclar recibos de ambos BIN v5.

## Prueba en Saturn con MODE

El candidato contiene una carpeta de juego con `game.bin` y `game.cue`.
Copiarla completa dentro de `Saturn` en el dispositivo usado por MODE, sin
renombrar solo uno de los dos archivos. Esta organización y el formato
BIN/CUE corresponden al [manual oficial de MODE, páginas 4 y 23](https://downloads.terraonion.com/mode_manual.pdf).

Arrancar desde cero, insertar un crédito con L, pulsar START, cambiar de
equipo y confirmar con A o C. Comprobar las direcciones y A/B/C durante el
partido, y dejar terminar el encuentro. Registrar modelo/región de Saturn,
versión de MODE y el punto exacto de cualquier parada o problema visual.
No se necesita cargar un estado de emulador ni copiar la BIOS al directorio
del juego.

## Límites conservados

- No se ha ejecutado en una Saturn física ni medido la temporización real de MODE.
- La emulación usa la BIOS aportada y configuración NA; otros BIOS y PAL necesitan comprobación propia.
- El respaldo continúa siendo volátil. No se promete conservación de récords tras apagar.
- P2, continuaciones repetidas, todos los equipos/modos y todas las acciones futbolísticas de B/C no tienen cobertura equivalente.
- Los flancos iguales anteriores al snapshot se fusionan; botones distintos no conservan orden. Un botón pulsado durante una transición puede llegar al contexto posterior. No se implementa caducidad por escena.
- La captura sonora anterior pertenece al checkpoint v4; no demuestra una sesión completa de audio correcta en v5 ni en hardware.
