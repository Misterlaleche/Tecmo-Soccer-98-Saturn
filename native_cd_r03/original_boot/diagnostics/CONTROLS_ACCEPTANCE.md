# Aceptación final de controles — receta preparada, sin ejecutar

Esta guía y los ocho archivos `events/accept_*.events` se prepararon por lectura
del código. **No son evidencia de una ejecución nueva.** Usar el build final
congelado y su propio linaje: si la entrega es M, todos los estados de aceptación
serán M. Los estados J/K sirven sólo como diagnóstico anterior.

M ya congelada en `work/build_m`: BIN SHA-256
`1b2beab775605147d1bc5f59034cb6f059aaddcf714a0339cfc5f9ffa6d725e8`.
La identidad y los límites se comprobaron aquí por lectura: fin kernel
`06003cf4`, fin runtime `002f6fec`. M incluye el refuerzo de pausa y no incluye
la reutilización de banco de audio propuesta en L. Estas lecturas no acreditan
todavía una captura M.

## Estado que se pretende demostrar

| Caso | Resultado nativo exigido | Revisión visual |
| --- | --- | --- |
| Start en partido P1 | Una pausa; `screen=4`, `pause_players=1`, reloj bloqueado | Menú RESUME / RETURN TO TITLE completo |
| Espera en pausa | VBlank y muestras avanzan; reloj, vueltas del motor, temporizador, actores y tareas permanecen iguales | Menú estable, sin carga ni corrupción |
| Start en pausa | Una reanudación, sin pausa extra; reloj y motor avanzan | Campo recuperado, texto de pausa retirado |
| A+B+C+Start mantenidos en partido | Un retorno al título, cero salidas BIOS, ninguna apertura New Game | Título original visible mientras aún se mantiene el acorde |
| Soltar y repetir el acorde en título | Endpoint BIOS explícito, con origen de juego verificado | Título original al principio; reproductor CD Saturn al final |
| Start P2 inactivo | Una transacción de inicio adicional, máscara1→3, sin pausa, monedas o créditos | Flujo original de incorporación/selección |
| P2 incorporado | Campo activo, TCB2D114 vivo, máscara3 y dos transacciones de inicio | Campo con ambos participantes configurados |
| Start con ambos activos | P2 puede pausar y P1 reanudar; P1 puede pausar y P2 reanudar | Cada menú se abre/cierra una vez |

La rama BIOS se prueba desde **el título original con Press Start**, no desde
New Game. Son estados distintos: ambos tienen `scene=1`, pero el título usa
`screen=0` y el overlay `screen=1`. El código del overlay cede al planificador
cada fotograma; la rama BIOS sólo exige `scene==1`, por lo que no hay una
exclusión estática del overlay. Esta receta no atribuye una prueba visual del
overlay a la salida desde el título original.

## Archivos de entrada y duración

Los números son milisegundos desde el primer poll SDL del inyector. No son
fotogramas nativos ni tiempos medidos en Saturn. Todas las marcas son
estrictamente crecientes, cada pulsación tiene liberación y el script acaba
sin teclas mantenidas. `events_manifest.json` conserva sus huellas.

| Archivo en `work/events` | Acción | Captura sugerida |
| --- | --- | ---: |
| `accept_p1_start.events` | P1 Start40, 450–850ms | 3s |
| `accept_p2_start.events` | P2 Start105, 450–850ms | 3s para pausa; 12s iniciales para incorporación |
| `accept_p2_confirm.events` | P2 A106, 800–1150ms | Según escena de selección/VIEW ya observada |
| `accept_both_confirm.events` | P1 A89 y P2 A106, 800/801–1150/1151ms | 16s desde el selector dual observado |
| `accept_p1_chord_hold.events` | A89/B90/C91/Start40 bajan450/451/452/453; suben4500/4501/4502/4503 | 6s |
| `accept_p1_chord_bios.events` | Mismo acorde, liberación1200/1201/1202/1203 | 5s |
| `accept_pause_return_menu.events` | P1 Down22, después A89 | 5s desde pausa |
| `accept_dual_p1_pause_p2_resume.events` | P1 Start450–850; P2 Start3000–3400 | 5s desde campo dual |

La pulsación sostenida deja las cuatro teclas simultáneamente abajo durante
4.047ms. La prueba sólo acredita ausencia de cascada **si se observa el título
antes de la liberación**. Si el retorno tarda más, no convertir un MCA final
en esa afirmación: conservar el intento y preparar otro evento más largo.

## Ejecución serial del propietario de las capturas

No iniciar una segunda instancia simultánea de Mednafen. Cada destino debe
ser nuevo y estar fuera del origen. No editar MCA, recibos, BIOS, disco ni
configuraciones de estados fuente. Conservar congelación antes/después.

```bash
TWC_ACCEPT_REPO=/workspace/scratch/2f91e6fc1137/tecmo-v9
TWC_ACCEPT_WORK=/workspace/scratch/2f91e6fc1137/tecmo-v9-work
TWC_ACCEPT_BUILD="$TWC_ACCEPT_WORK/build_m"  # Sólo después de congelar M.
TWC_ACCEPT_TAG=m
TWC_ACCEPT_BIOS=/workspace/scratch/2f91e6fc1137/project_sources/02-mpr-17933-2-.bin
TWC_ACCEPT_REAL="$TWC_ACCEPT_REPO/cd_environment/mednafen/AppDir/AppRun"
TWC_ACCEPT_INPUT="$TWC_ACCEPT_REPO/native_cd_r03/boot_analysis/input_injection"
TWC_ACCEPT_MEDNAFEN="$TWC_ACCEPT_REAL"

twc_accept_capture() {
    local from="$1" to="$2" seconds="$3" event="${4-}"
    local args=("$TWC_ACCEPT_REPO/native_cd_r03/tools/capture_resume.py"
      "$TWC_ACCEPT_WORK/$from" "$TWC_ACCEPT_BUILD/game.cue"
      --out-dir "$TWC_ACCEPT_WORK/$to" --seconds "$seconds"
      --bios "$TWC_ACCEPT_BIOS" --mednafen "$TWC_ACCEPT_MEDNAFEN"
      --movie-dir /tmp/tecmo-v9-movies)
    if test -n "$event"; then
        args+=(--input-preload "$TWC_ACCEPT_INPUT/build/libtwc_sdl_input.so"
               --input-script "$TWC_ACCEPT_WORK/events/$event")
    fi
    python3 "${args[@]}"
}
```

Los comandos siguientes son una receta para el propietario, no una orden de
ejecución ciega. Comprobar el estado requerido tras cada captura. El helper de
continuidad exige `source_native_frames > recorded_video_frames + 120`. No
relajar ese límite: las pruebas parten de un campo maduro. Si un origen no lo
cumple, acortar la captura o continuar antes mediante un nuevo checkpoint
válido; no utilizar descendientes de un intento rechazado.

### 1. Pausa, espera y Resume

Desde `m_match` observado con `scene=5`, `match_active=1`, jugadores1:

Además, el estado16 de TCB2 en`06078058` debe ser no nulo y su entrada en
`06078060` debe ser`0600d114`. Es el controlador completo de partido; su
identidad no depende del SP/PR actual ni de esperar un número concreto de
fotogramas. Gol/córner se procesan en otras tareas. El selector tras incorporar
P2 puede conservar `match_active=1`: esa bandera por sí sola no prueba campo.

```bash
twc_accept_capture m_match m_controls_pause 3 accept_p1_start.events
twc_accept_capture m_controls_pause m_controls_pause_hold 10
twc_accept_capture m_controls_pause_hold m_controls_resume 3 accept_p1_start.events
```

Comparar pausa→espera, no campo→pausa, para demostrar inmovilidad: los primeros
450ms antes de pulsar Start contienen juego normal. El primer Start se drena
hasta su liberación; no debe cerrar inmediatamente el menú. Resume también
espera la liberación antes de devolver el planificador.

La opción RETURN TO TITLE merece una rama corta independiente desde
`m_controls_pause_hold`, con `accept_pause_return_menu.events`, 5s. Exigir
`returns+1`, título `screen=0`, `players=0`, `match_active=0`, menú no reabierto y
sin texto P2 residual en filas52/53. La limpieza actual llama
`06009f58(0,50,88,6)` tras `06006df2`; no cambia el mapa de otras escenas.

### 2. Acorde mantenido y salida BIOS

Desde el campo reanudado, la captura de 6s puede usar el observador existente
en lugar del helper directo. **Es la misma única ejecución**; el observador
lanza el helper y sólo lee `/proc/PID/mem` con `O_RDONLY`:

```bash
python3 "$TWC_ACCEPT_REPO/native_cd_r03/original_boot/diagnostics/observe_title_transition.py" \
  --source "$TWC_ACCEPT_WORK/m_controls_resume" \
  --out-dir "$TWC_ACCEPT_WORK/m_controls_chord_title" --seconds 6 \
  --build-dir "$TWC_ACCEPT_BUILD" --repo "$TWC_ACCEPT_REPO" \
  --bios "$TWC_ACCEPT_BIOS" --mednafen "$TWC_ACCEPT_REAL" \
  --input-preload "$TWC_ACCEPT_INPUT/build/libtwc_sdl_input.so" \
  --script "$TWC_ACCEPT_WORK/events/accept_p1_chord_hold.events"
```

Exigir al menos30 periodos nativos observados con `scene=1`, `selected=0`,
`console_screen=0` y `(~native_raw[0] & 0x0f00)==0x0f00`. Es una observación
asíncrona acotada, no una medición exacta del instante de salto. El MCA final
debe conservar `returns+1`, `bios_exits` sin aumento, `chord_latched=0` tras
soltar y el título original. Revisar el vídeo además del estado.

Después, sin Start suelto intermedio y sin abrir New Game:

```bash
twc_accept_capture m_controls_chord_title m_controls_bios 5 accept_p1_chord_bios.events
```

El segundo acorde comienza450ms después de reanudar el título. La liberación
completa del primer acorde ya quedó registrada al final de su captura. La
implementación sólo rearma cuando ambos mandos han soltado todos A/B/C/Start;
mezclar botones de mandos distintos no forma un acorde.

**BIOS es terminal.** Es esperable que `resume_verified=false` al sustituirse
la RAM del juego. No modificar ese recibo ni la puerta de continuidad. Auditar
con `verify_chain.py --terminal-bios m_controls_bios` y un registro de revisión
visual ligado al SHA real del MP4. El registro debe identificar un fotograma
inicial del título y otro final del reproductor CD Saturn, ambos bajo el
directorio de esa captura y con sus SHA. No usar ese MCA como padre de juego
nativo ni exigir a sus bytes reutilizados que conserven el contador BIOS.

### 3. P2 entra durante partido y ambos mandos pausan

La configuración actual K deja P2 sin teclas. Usar el wrapper existente en
cada captura de esta rama; mantiene P1 y genera `two_pad_launcher.json` en
el destino, sin editar el origen:

```bash
export TWC_MEDNAFEN_REAL="$TWC_ACCEPT_REAL"
TWC_ACCEPT_MEDNAFEN="$TWC_ACCEPT_INPUT/mednafen_two_pads.py"
twc_accept_capture m_match m_controls_p2_join 12 accept_p2_start.events
```

P2 Start es105; A/B/C106/107/108; arriba/abajo/izquierda/derecha109/110/111/112.
No insertar monedas: la política de consola conserva sus contadores en cero.
El wrapper usa el config copiado por el helper y registra que no hay colisión
con P1, comandos de reset/salida ni multitaps. Verificar también el config
guardado y `actual_argv` del recibo, no sólo que el wrapper se invocó.

El Start inactivo conserva la incorporación **original**: `8ba0` devuelve1 a
`683a`, se retiran tareas2/3, hay una espera60, fade y limpieza `6df2`, y el
coordinador continúa. No se transforma instantáneamente un MCA de jugadores1
en una prueba de campo dual. Primero exigir un inicio adicional en la suma
`starts0+starts1`, máscara3 y cero nuevas pausas. Los contadores de664 no tienen
una correspondencia fija con el mando físico: en la rama8bfc/8c0a el original
lee Start P2 y pasaR4=0; en8c24/8c32 pasaR4=1. No imponer `[1,1]`.

La observación diagnóstica K llegó al selector dual tras12s: máscara3,
`match_active=1` residual, TCB2entry85e6/SPc7794 y TCB3entry7f3c/SPc73e0,
marcadores1P/2P visibles, contadores `[2,0]`. Confirmar **ambos** equipos con
`accept_both_confirm.events` durante16s llevó directamente al campo BRA–ARG;
esa rama no exigió un VIEW intermedio. La aceptación final debe repetirlo con
M y conservar sus propios recibos; K no se reetiqueta.

```bash
twc_accept_capture m_controls_p2_join m_controls_duam_match 16 accept_both_confirm.events
```

Usar esta segunda línea sólo tras observar el selector. Hacer continuaciones
neutrales separadas si todavía carga. No enviar confirmaciones a una escena
desconocida ni atribuir al botón una confirmación producida por timeout.

Antes de las pausas duales hace falta un nuevo checkpoint, aquí llamado
`m_controls_duam_match`, con `scene=5`, `match_active=1`, `selected_players=3`,
TCB2 vivo con entradaD114 y dos transacciones de inicio. La captura debe
mostrar el campo, no TEAM SELECT. Los actores actuales se registran: durante
la cuenta inicial K mostró índiceP1=63 (sin asignación actual) y P2=21,
flags8005. No exigir dos asignaciones simultáneas para probar pausa dual ni
convertir esa ventana en evidencia de movimiento de ambos jugadores.
Si el original conduce a
un modo diferente, registrar ese resultado y resolverlo; no alterar la RAM
para fabricar la máscara3.

```bash
twc_accept_capture m_controls_duam_match m_controls_dual_pause_p2 3 accept_p2_start.events
twc_accept_capture m_controls_dual_pause_p2 m_controls_dual_resume_p1 3 accept_p1_start.events
twc_accept_capture m_controls_dual_resume_p1 m_controls_dual_cycle 5 accept_dual_p1_pause_p2_resume.events
```

El primer MCA pausado debe tener `pause_players=3`. La última captura demuestra
la dirección recíproca P1 pausa→P2 Resume mediante vídeo y deltas1/1, con máscara3
conservada. La prueba de inmovilidad larga ya se hizo en la primera rama; no
hace falta repetirla salvo discrepancia. Un P2 todavía inactivo que pulsa
Start **durante** una pausa P1 se descarta al reanudar; no es la incorporación
probada aquí y no se ha cambiado esa política.

## Verificación de estados y procedencia

Ejecutar primero el auditor independiente existente con el build final y
todos los endpoints nativos. `--run` se repite; el auditor recorre sus padres.
La salida BIOS requiere su revisión visual por separado.

Si un antecesor de rendimiento se capturó deliberadamente sólo como estado,
declarar su nombre concreto con `--state-only` (por ejemplo `m_select` o
`m_confirm`, sólo si ése es su recibo real). Eso acredita su estado y linaje,
no imágenes ausentes. No aplicar esa excepción a las capturas visuales de
aceptación ni al endpoint BIOS. Los diagnósticos J/K del nuevo verificador
usan sus antecesores select/confirm declarados expresamente de ese modo.

```bash
python3 "$TWC_ACCEPT_REPO/native_cd_r03/original_boot/diagnostics/final_review/verify_chain.py" \
  --build "$TWC_ACCEPT_BUILD" --work "$TWC_ACCEPT_WORK" \
  --freeze "$TWC_ACCEPT_BUILD/freeze_manifest.json" \
  --run m_controls_resume --run m_controls_chord_title \
  --run m_controls_dual_cycle --output "$TWC_ACCEPT_WORK/control_acceptance/m_chain.json"
```

`control_acceptance/verify_controls.py` consume ese JSON, verifica sus hashes
de MCA/recibo contra los archivos actuales y relee kernel/runtime exactos
desde el manifiesto congelado. No fija direcciones enlazadas de estructuras.
Los valores originales sí están declarados: scene792a5, jugadores97148,
match_active792af, vueltas764d8, temporizador7654e, gate03f00, actores
76f48..77f18 y tabla de37 tareas78038..78288.

Ejemplo, con rutas abreviadas únicamente mediante variables:

```bash
python3 "$TWC_ACCEPT_WORK/control_acceptance/verify_controls.py" \
  --repo "$TWC_ACCEPT_REPO" --build "$TWC_ACCEPT_BUILD" --work "$TWC_ACCEPT_WORK" \
  --chain "$TWC_ACCEPT_WORK/control_acceptance/m_chain.json" \
  --case pause-hold --before m_controls_pause --after m_controls_pause_hold \
  --output "$TWC_ACCEPT_WORK/control_acceptance/m_pause_hold.json"
```

Casos restantes: `pause-enter --player 1`, `resume --player 1`, `title-chord`
(añadir `--live .../m_controls_chord_title_live.jsonl`), `title-menu`, `p2-join`,
`dual-ready` (sólo `--after`), `pause-enter --player 2`, `resume --player 1` y
`dual-cycle`. Cada par normal debe ser padre→hijo directo. `snapshot` permite
inspección sin afirmar un comportamiento. El verificador entrega una
conclusión **nativa**, con revisión visual y audibilidad explícitamente aparte.

## Sonido y alcance físico

`capture_resume.py` usa `-sound 0`; sus MP4 no acreditan audio audible. En pausa
no se reprograma el audio: se detienen las tareas SH-2, mientras SCSP/68000
pueden continuar reproduciendo el sonido ya programado. Por eso el verificador
exige que no haya comandos nuevos de sonido/error durante la pausa, pero
**no** exige que toda RAM SCSP o el PC68000 se congelen. Esos campos se guardan
como observaciones, no como criterio de silencio o música correcta.

Para verificar que M conserva sonido después de Resume, una continuación
neutral de3s desde `m_controls_resume` con el helper ya auditado basta como
ventana adicional concreta; no admite eventos:

```bash
python3 "$TWC_ACCEPT_REPO/native_cd_r03/tools/capture_audio_resume.py" \
  "$TWC_ACCEPT_WORK/m_controls_resume" "$TWC_ACCEPT_BUILD/game.cue" \
  --out-dir "$TWC_ACCEPT_WORK/m_controls_resume_audio" --seconds 3 \
  --bios "$TWC_ACCEPT_BIOS" --mednafen "$TWC_ACCEPT_REAL" \
  --movie-dir /tmp/tecmo-v9-movies --keep-movie
```

Exigir recibo `capture_validated=true`, continuidad exacta, WAV estéreo44100Hz
con muestras válidas y revisión audible real. PCM no vacío o RMS no nulo no
demuestran por sí solos música correcta. Si no se ejecuta/escucha, declarar
audio no comprobado en esta imagen. Esta captura no convierte el vídeo mudo
de los controles en evidencia sonora.

**Pendiente físico:** ninguna de estas observaciones acredita todavía el
build final en Saturn/MODE. La comprobación física deberá usar el BIN/CUE
exacto, dos mandos, pausa larga/Resume, retorno por menú, acorde mantenido sin
cascada y segundo acorde desde el título, además de imagen y sonido reales.
Las pruebas anteriores de otra versión no se trasladan a esta imagen.

## Fuentes revisadas

`console_controls.c/.h`, `console_controls_tail.s`, `console_runtime.c`,
`console_ui.c`, `console_gateway.c`, el EPR World Cup verificado y su flujo
`8ba0→683a`, `capture_resume.py`, `capture_audio_resume.py`,
`mednafen_two_pads.py`, `test_second_pad.py`, `inspect_input_progress.py`,
`observe_title_transition.py` y `final_review/verify_chain.py`. No se ha
ejecutado emulación por este revisor. Tras observar la bandera residual en K,
el propietario autorizó el refuerzo de producción para M: estadoTCB2 no nulo
y entradaD114, +32B de código y0B de estado. Sus17 escenarios pasan, incluidos
dos rojos previos (selector residual y tarea retirada); el contrato conserva
38 preimages, el SHA del controlador y sus dos referencias originales.
`guard_join_red.txt`, `guard_join_green_final.txt` y `guard_join_size.json`
documentan esa comprobación de host/SH-2, no una ejecución M.
