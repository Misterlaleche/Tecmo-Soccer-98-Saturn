# Candidato v5: A/B/C durante cargas de CD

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

| Artefacto ejecutado | SHA-256 |
|---|---|
| BIN | `0ebd82972df54ebcf48a21f9946a4f4a4dd64d8e031abca29f1c68d5bc743906` |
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

Con la opción nueva desactivada, KERNEL/TRANSFER/PROGRAM coinciden byte a
byte con los tres hashes del checkpoint v4. Su imagen y estados se conservan
separados. La comparación no exige igualdad del ISO, que contiene fechas.

## Prueba del problema original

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

Los tres casos pasan 30 condiciones cada uno en `verify_cd_delivery.py`.
Comprueban los dos enlaces de reanudación, hashes de MCA/recibos/disco/kernel,
configuración real de botones, liberación física/nativa/SGL, programa original,
cola exacta, reconocimiento, temporizador positivo y crédito inalterado. A/C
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

## Pruebas de fuentes

El contrato de acciones utiliza el publicador nativo real y pasa 7.155
aserciones en 268 casos: todas las combinaciones de ambos jugadores,
120 ticks sin snapshot, pulsaciones mantenidas, duplicados SGL retrasados,
bits ajenos, coalescencia y restauración del SR. La producción anterior
START-only falla el mismo contrato.

Las pruebas del parser pasan 12 métodos, con MCA sintéticos completos y los
lectores reales, más lectura de estados reales v4/v5. Las opciones de build
pasan 13 métodos. `tools/check_sources.py` incluye estos contratos junto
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

La última orden necesita el BIN y los estados exactos del checkpoint v5;
recompilar puede cambiar fechas del disco. No reanudar estados v4 con v5.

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
