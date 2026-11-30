# Tecmo World Cup ’98 v9.1 — carga acotada, CD/MODE y SAROO

> **Documento histórico de N/S.** El usuario comunicó después una regresión
> de vídeo en Saturn/MODE con N: primer loader mal representado, otro loader
> distinto, temblor y césped ausente. N queda retirado como recomendación
> vigente. La [guía v9.2](CONSOLE_V9_2.md) describe V/W y la política actual:
> un único LOADING inicial, sin loader antes del partido ni durante el juego.
> Los resultados y la política de dos momentos que siguen se conservan como
> historial; no prueban estabilidad física ni acreditan las imágenes V/W.

Esta revisión limita la pantalla de carga a los dos momentos solicitados y
prepara dos distribuciones independientes. El comportamiento de v9 M y sus
capturas quedan como historial; no acreditan las imágenes nuevas.

## Imágenes

| Destino | BIN distribuido | CUE distribuido |
| --- | --- | --- |
| CD/MODE, build N | `CD_MODE/TecmoWorldCup98.bin` | `CD_MODE/TecmoWorldCup98.cue` |
| SAROO, build S | `SAROO/TecmoWorldCup98.bin` | `SAROO/TecmoWorldCup98.cue` |

Los dos BIN miden 16.595.712 bytes. Identidades SHA-256:

- N: `77025c5922c4696af13871fc15bb760ed4da27ff78d6cda3825cd2541aa11851`.
- S: `37b8af9afdd7952e33d9afb0b7a90bee1fb0bf754a547d5aea91d3024bd4e20f`.

El cambio de nombre sólo afecta a los archivos de distribución y a la línea
FILE del CUE. Cada freeze técnico conserva `game.bin` y `game.cue` para que los
recibos, estados y herramientas de comprobación mantengan su identidad.

## Cuándo aparece LOADING

| Momento | Panel de carga |
| --- | --- |
| Arranque inicial anterior al primer logo Tecmo | Sí |
| Título, menú y attract | No |
| Entrada al selector de equipos y cambios de equipación | No |
| Precarga de VIEW y elección interactiva de la vista | No |
| Preparación final del partido tras confirmar la vista | Sí |
| Preparación directa de partido a dos jugadores o siguiente ronda | Sí |
| Pausa y regreso al título | No |

Una lectura de CD, un fondo negro o un caller antiguo ya no conceden permiso
para dibujar. El estado se arma en los puntos nativos de la transición y se
cancela al entrar en el selector o VIEW. El primer logo Tecmo cierra el permiso
de arranque; la primera apertura de imagen posterior al panel cierra el de
partido. Así los fundidos originales del attract conservan su presentación.

El contrato `console/contracts/loading_display.json` guarda 39 preimágenes y
los cinco pools redirigidos. Los wrappers conservan los argumentos del juego,
incluido el quinto argumento de pila de VIEW. La palabra runtime+20 pasa de
`sequence` a `loading_scope`; los inspectores distinguen los builds anteriores.
La barra continúa usando bytes realmente transferidos en la lectura actual.

## Controles y optimizaciones conservadas

Se mantienen la compresión sin pérdida de recursos, los lotes de lectura y la
caché de tres equipaciones del selector individual y el recorrido de lectura de
CD. Los tiempos físicos de estas imágenes aún no se han medido.

- `P2 Press Start` aparece en amarillo-naranja durante el juego.
- Start de un jugador activo abre la pausa durante el partido.
- Resume continúa; Return to Title vuelve al título.
- A+B+C+Start en un mismo mando vuelve al título.
- Soltar la combinación y volver a pulsarla en el título sale a la BIOS.
- Start de P2 incorpora al segundo jugador y no pausa la selección de equipos.

## Perfil SAROO

El build S se selecciona explícitamente con `--saroo`; kernel y overlay llevan
marcadores que impiden mezclarlos con los de CD/MODE. Conserva el ajuste de
ASR0 `38803880` utilizado por el cargador SAROO. La inicialización del backup
se obtiene del descriptor ROM `20000958`, manteniendo las guardas de ROM,
biblioteca y workspace. El perfil CD/MODE conserva la ruta anterior.

Las opciones se guardan en la memoria interna de Saturn, dispositivo 0. Este
perfil no usa los guardados virtuales de SAROO para las opciones, no modifica
su firmware y conserva el hook de salida de su cargador. La justificación,
fuentes primarias y hashes están en `console/contracts/saroo.json`.

En la tarjeta SAROO, los dos archivos de la pareja se colocan juntos en
`/SAROO/ISO/TecmoWorldCup98/`. Las imágenes ejecutadas en Mednafen no sustituyen
una comprobación con el cartucho y Saturn físicos.

## Memoria y fuentes de cada variante

No se amplía ninguna reserva ni se exige expansión de RAM. La ventana
privada termina en `06004000`; el runtime sigue entre `002f6648..002f7000` y
conserva 32 bytes de estado. La cola de paletas `002ff800..00300000` sigue viva.

| Reserva | N | S |
| --- | --- | --- |
| Fin del kernel | `06003d00` | `06003cfc` |
| Espacio libre del kernel | 0 bytes | 4 bytes |
| Fin del runtime | `002f7000` | `002f7000` |
| Espacio libre del runtime | 0 bytes | 0 bytes |

Dos refactors equivalentes de capacidad y registro de errores liberan 40 bytes
de kernel. El helper `name_size` ocupa sólo los 28 bytes auditados de
`06006d7c..06006d98`; el servicio de backup de 52 bytes vuelve al kernel. Los
consumidores vivos adyacentes quedan protegidos por sus preimágenes.

Las dos variantes comparten exactamente 98 fuentes de proyecto. El único input
de compilación derivado que cambia es `payload_generated.h`: conserva los
FNV, tamaños y fin de kernel propios del perfil. El empaquetador comprueba sus
bytes contra el artefacto congelado y sus siete constantes contra el manifiesto.
Cada copia se conserva en el freeze; no se presenta como una fuente común
idéntica. El resto de las fuentes se coteja íntegramente con el commit publicado.

## Reconstrucción

Usar los chips World Cup verificados, el SDK y los recursos documentados en
[RECUPERAR.md](RECUPERAR.md). Desde la raíz del repositorio:

```sh
python3 native_cd_r03/original_boot/build_original.py --retail-handoff --config634 \
  --game-adapters --native-input --native-backup --rtc-io-rebase \
  --compact-diagnostics --start-edge-latch --action-edge-latch --timing-full \
  --transient-boot --input-before-intback --console-mode \
  --console-cd-compression --console-kit-cache
```

Para SAROO se añade `--saroo`. Guardar y verificar cada resultado antes de
compilar el siguiente perfil. Una reconstrucción puede cambiar las fechas ISO
y el SHA del disco: no permite reetiquetar capturas históricas como si fueran
una ejecución nueva. Los límites de memoria actuales están ocupados y cualquier
cambio posterior necesita volver a verificar el mapa completo.

## Evidencia de esta revisión

El índice de [verificación v9.1](evidence/console_v9_1_20261130/README.md)
identifica cada freeze, sus capturas y el alcance de la revisión. Las pruebas de
host, compilación SH-2, ejecución de Mednafen y hardware físico se registran por
separado.
