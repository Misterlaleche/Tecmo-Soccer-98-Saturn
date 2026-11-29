# Controles y primer partido desde CD

> Este documento conserva el checkpoint histórico de la imagen `145c51c5…07d49`. La imagen posterior integra el tiempo completo, supera su parada de cierre y vuelve a la demostración. Véanse [CIERRE_Y_AUDIO.md](CIERRE_Y_AUDIO.md) y [ESTADO.md](ESTADO.md) para el estado actual.

## Resultado observado

La imagen `145c51c51db1e7d8bbafcd4c1343e3f9ae6b9c517192bf6efc08799abdc07d49` arranca de nuevo en `run16`, acepta moneda y START y alcanza la selección original. Las continuaciones verificadas cambian Brasil por Japón, confirman el equipo antes del timeout, atraviesan VIEW MODE y llegan al partido Japón–Escocia. `run20_video` muestra el marcador 0–0 y el reloj 77; el informe conserva 93 lecturas, 88 ajustes RTC y ningún error o trampa. Las imágenes son fotogramas de la grabación de Mednafen.

Cada continuación verifica la identidad del disco, BIOS, estado de origen y nuevo estado, además de los contadores del residente. Una continuación no se describe como un nuevo arranque. Los controles entran por eventos normales SDL que consume el emulador; los comprobadores no escriben RAM emulada.

## Causa y adaptación del muestreo

El VBlank original llamaba a SGL antes de `0x610`. Con la configuración observada, SGL inicia INTBACK (`0x10`) de forma asíncrona y devuelve el control mientras el SMPC está ocupado. El lector nativo se ejecutaba después y conservaba indefinidamente la última muestra. Tanto el arranque continuo `run15` como las continuaciones anteriores reproducían el problema. Una captura deliberadamente parcial con derecha mantenida demostraba que el botón llegaba al periférico emulado.

La fuente de Mednafen 1.32.1 sitúa su subfase 29 en una espera normal del final de VBlank, posterior a la continuación del estado. No era una petición de reconocimiento perdida. La adaptación mantiene el guard de ocupado y adelanta la llamada nativa a la petición SGL.

`--input-before-intback` modifica el bloque EPR `[0x5e748,0x5e784)`. Son 60 bytes de extensión, con 56 bytes diferentes respecto al original. Conserva la espera FRT, las dos rutas del flag, las referencias a las mismas tablas y el callback posterior. No añade código al kernel ni mueve la frontera del residente. Revertir exclusivamente ese bloque reconstruye byte por byte el PROGRAM.BIN anterior.

La revisión independiente interpreta 512 casos de registros/flags/llamadas y rechaza tres mutaciones inseguras. El verificador del disco obtiene los archivos directamente de sectores MODE1/2352 y compara el bloque realmente cargado en RAM. El integrador comprueba 22 condiciones con el ISO preservado.

| Dato | Antes, `run14` | Después, `run16` |
|---|---:|---:|
| Interrupciones nativas | 9.627 | 9.631 |
| Muestras de mando | 3.681 | 9.631 |
| SMPC ocupado | 5.946 | 0 |
| Lecturas completas | 68 | 68 |
| Inicio P1 / créditos restantes | 1 / 0 | 1 / 0 |

Los dos arranques usan el mismo horario de cuatro eventos de moneda y START. Las diferencias de duración emulada se conservan en los informes; no se igualan artificialmente los contadores.

## Cambio de equipo y A antes del timeout

`run16_right` parte de `run16_video` y recibe únicamente derecha, pulsada y soltada. El equipo P1 en `06076552` cambia de 0 a 1 y el cursor de la columna 1 a la 2, conservando la fila 0. El equipo resulta de la misma tabla original. Hay 117 interrupciones y 117 muestras nuevas, sin ocupado. El periférico, el muestreador nativo y SGL terminan neutros.

La primera A (`run16_confirm_a`) coincide con la carga síncrona de las texturas japonesas y no acredita confirmación. Durante esa carga, el capturador del bucle principal todavía no se ejecuta. Otra rama (`run17_confirm_a`) termina con contador cero: se conserva como observación ambigua entre A y timeout, y el verificador de aceptación previa al timeout la rechaza.

La rama probatoria es `run17_menu_ready` → `run17_a_early`. El contador pasa de 9 a 8. La tarea original pasa del PR guardado `06051bb8` con R11 = −1 al PR `06051c14` con R11 = 0, dentro de la espera posterior a una confirmación. Las 63 llamadas al temporizador más los 56 frames de esa espera explican exactamente los 119 frames observados. Desde el estado de partida harían falta al menos 534 llamadas al temporizador para agotar el contador. Solo hubo una pulsación y liberación de A. Las 16 condiciones del verificador pasan.

## Recorrido hasta el campo

| Captura | Observación | Lecturas / ajustes RTC |
|---|---|---:|
| `run16_video` | TEAM SELECT, Brasil | 68 / 63 |
| `run16_right` | Cursor en Japón; texturas en carga | 68 / 63 |
| `run17_a_early` | Confirmación antes del timeout, contador 8 | 70 / 65 |
| `run18_video` | Transición negra; motor activo | 76 / 71 |
| `run19_video` | VIEW MODE, NORMAL, contador 6 | 85 / 80 |
| `run19_view_a` | A enviada y nueva carga iniciada | 85 / 80 |
| `run20_video` | Partido JPN–SCO, 0–0, reloj 77 | 93 / 88 |
| `run21_neutral`, `run21_right`, `run21_action_a` | Ramas desde el mismo estado de partido para contrastar controles | 93 / 88 |

Cada estado de esta tabla pasa 13 comprobaciones del residente y 13 de continuidad RTC. Eso acredita su integridad acotada; la atribución de controles se apoya además en los verificadores específicos.

## Movimiento dentro del partido

`run21_neutral` y `run21_right` parten del mismo estado de `run20_video`. Solo la segunda rama recibe derecha. Las 19 comprobaciones del contraste vinculan el actor 2, en `060770a8`, al jugador humano y al puerto 0. La dirección objetivo del actor pasa de `c186` a `4000`, y la orientación actual también termina en `4000`: es el valor exacto que produce la tabla original para el bit de dirección `8000` con rotación de cámara cero. La continuación de su tarea humana pasa de la espera en `0601b09c` al movimiento/deceleración en `0601b148`.

La rama neutral avanzó 100 frames y la de dirección 102. El informe conserva esa diferencia y no atribuye toda la divergencia de posiciones exclusivamente al botón. El vínculo del actor, su campo de dirección y el estado de su rutina proporcionan la evidencia específica del control. El recibo SDL tiene la pulsación y la liberación completas; kernel, muestras nativas y contabilidad de créditos permanecen válidos.

`run21_action_a` parte del mismo estado y recibe únicamente A, pulsada y soltada. Las 16 comprobaciones de su verificador reconstruyen la pila según los prólogos originales: selector 1, actor 3, puerto humano 0 y cadena `0601ae2c` → `0601b5c6` → `06027268`, suspendida en `06027340`. En ese camino, el selector 1 procede del bit `0400` del registro anterior de pulsación. La captura avanza 83 interrupciones y 83 muestras correctas, con cero ocupado. El cambio de estado y dueño de la pelota aporta evidencia adicional; no se le asigna la etiqueta de tiro o pase sin comprobar ese contrato.

La continuación `run22` deja avanzar el encuentro durante otros 85 segundos y sigue activa, sin nuevos errores. `run22_video` muestra Japón 0–Escocia 1, un saque del portero japonés y reloj 16. Esto acredita progreso del encuentro, no su finalización.

`run23_video` muestra posteriormente la escena del árbitro con los jugadores. `run24` inicia nuevas cargas y termina activo con 101 lecturas. `run25` llega a la siguiente dependencia concreta: una **parada controlada en `0x688`, comando `0x20`**, llamada desde `06005d64` y retorno `06005d68`. Tiene 103 lecturas completas, error cero y los 9.180 bytes inicializados del kernel intactos. Las 15 comprobaciones del estado terminal esperado pasan. La transición posterior al encuentro todavía no queda completada.

## Identidades y reproducción

| Artefacto | SHA-256 |
|---|---|
| BIN ejecutado | `145c51c51db1e7d8bbafcd4c1343e3f9ae6b9c517192bf6efc08799abdc07d49` |
| ISO equivalente | `9517f54a3fb7ff92b7fbb31dd7289a6130f6eef3b2a407eb3b91c882c8554f54` |
| PROGRAM.BIN | `f02e3e0f48e499c8b11a32a7914c0eeb185f52dffb771e49984492dad48e95a9` |
| Kernel | `78ed6d24bf4f8175a36fb96a79da35c4a3dc293c82706bf1e703c36697445493` |

La configuración es:

```sh
python3 native_cd_r03/original_boot/build_original.py \
  --retail-handoff --game-adapters --native-input --native-backup \
  --region-word 0x4000 --rtc-guard-trace --rtc-io-rebase \
  --start-edge-latch --timing-begin --input-before-intback
```

Para inspeccionar el bloque del build y del estado real:

```sh
python3 native_cd_r03/boot_analysis/input_injection/verify_vblank_build.py \
  --run-dir native_cd_r03/original_boot/evidence/run16 \
  --output local_vblank_review.json
python3 native_cd_r03/boot_analysis/input_injection/verify_team_confirm.py \
  native_cd_r03/original_boot/evidence/run17_menu_ready \
  native_cd_r03/original_boot/evidence/run17_a_early \
  --output local_confirmation_review.json
python3 native_cd_r03/boot_analysis/input_injection/compare_match_direction.py \
  native_cd_r03/original_boot/evidence/run20_video \
  native_cd_r03/original_boot/evidence/run21_neutral \
  native_cd_r03/original_boot/evidence/run21_right \
  --output local_match_direction_review.json
python3 native_cd_r03/boot_analysis/input_injection/verify_match_action_a.py \
  native_cd_r03/original_boot/evidence/run20_video \
  native_cd_r03/original_boot/evidence/run21_action_a \
  --output local_match_action_review.json
```

Los estados, discos y vídeos exactos acompañan al código en los checkpoints privados. El repositorio guarda las fuentes, recibos, huellas y comprobadores.

## Límites de este checkpoint y evolución posterior

La imagen usa el perfil v4, con retención de START. A/B/C siguen el camino original y una pulsación completa durante una carga síncrona puede perderse. Existe un prototipo aislado para retener A/B/C/START: 7.155 comprobaciones de host, incremento medido de 36 bytes y cuatro bytes libres en el mapa histórico de este documento. No se ha integrado ni ejecutado; requiere un perfil v5 explícito porque cambia la representación de los pendientes. Puede entregar una acción en el contexto siguiente, y varias pulsaciones iguales se fusionan.

En esta imagen histórica, los comandos de estadísticas de tiempo `0x688/0x01/0x20/0x21` terminan en una trampa registrada. `run25` demuestra ahora la necesidad real de `0x20` al cerrar el tiempo de P1. El módulo completo ya tiene contrato de host, pero su enlace medido necesita 280 bytes más que el espacio disponible. El build posterior resolvió la reserva trasladando solo la inicialización temporal e integró el servicio completo; un arranque nuevo y la comparación run31_video→run32 verifican los efectos de cierre. Esta página no cambia las identidades ni resultados del disco anterior. El sonido está desactivado en estas capturas históricas; la captura PCM posterior se documenta por separado. La prueba en Saturn/MODE físico sigue pendiente.
