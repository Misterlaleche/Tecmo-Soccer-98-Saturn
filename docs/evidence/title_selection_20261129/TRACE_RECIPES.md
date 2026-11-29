# Reproducir la medida título → selector

## Herramientas portables

- `observe_title_transition.py`: lanza el capturador existente y lee `/proc/PID/mem` con
  `O_RDONLY`. Localiza HWRAM solo después de comprobar el KERNEL completo,
  el tramo original del bucle principal y la identidad del informe v5/208.
  No pausa la CPU emulada ni escribe memoria o estados. Todos los paths de
  repositorio, build, BIOS y emulador son argumentos obligatorios.
- `analyze_title_transition.py`: inspección posterior de los MCA, recibos, ELF/BIN,
  ISO, recursos y logs. Comprueba la cadena, los eventos originales, el trabajo
  equivalente y la contabilidad completa de sectores/lotes/comandos.
- `verify_title_team_confirm.py`: copia explícita del verificador histórico de
  confirmación. Amplía únicamente el límite superior histórico 10 al valor
  original 20, y añade la comprobación de `e314` en EPR `0x521d6` y del literal
  `0x060970c4`. Conserva los controles de fuente, eventos, temporizador,
  primera espera posterior a confirmar y continuidad. El JSON identifica el
  hash del verificador del que deriva. El verificador histórico queda intacto.

Los ficheros `observe_live_v1_frozen.py` … `observe_live_v7_frozen.py` conservan
las versiones exactas usadas por los logs históricos. Sus metadatos identifican
el hash pertinente; el nombre actual no sustituye esa identidad.

## Captura nueva

Usar variables propias del trabajo. Estos placeholders se sustituyen por las
ubicaciones reales; no se necesita alterar configuraciones globales.

```sh
TWC_REPO=/ruta/al/repositorio
TWC_BUILD=/ruta/al/build_congelado
TWC_BIOS=/ruta/a/la/bios.bin
TWC_EMULATOR=/ruta/a/AppRun
TWC_INJECTOR=/ruta/a/libtwc_sdl_input.so
TWC_EVIDENCE=/ruta/a/evidencia_nueva

python3 "$TWC_REPO/native_cd_r03/original_boot/diagnostics/observe_title_transition.py" \
  --repo "$TWC_REPO" --build-dir "$TWC_BUILD" \
  --bios "$TWC_BIOS" --mednafen "$TWC_EMULATOR" \
  --out-dir "$TWC_EVIDENCE/fresh" --seconds 40
```

El presupuesto es de host y **no es una medida de carga**. Cada directorio de
salida debe ser nuevo. Se conserva el CUE/BIN concreto, el residente y el MCA;
no se reanuda un estado entre builds aunque PROGRAM o TRANSFER coincidan.

Para una rama con entrada normal SDL:

```sh
python3 "$TWC_REPO/native_cd_r03/original_boot/diagnostics/observe_title_transition.py" \
  --repo "$TWC_REPO" --build-dir "$TWC_BUILD" \
  --bios "$TWC_BIOS" --mednafen "$TWC_EMULATOR" \
  --input-preload "$TWC_INJECTOR" --script inicio.events \
  --source "$TWC_EVIDENCE/title_ready" \
  --out-dir "$TWC_EVIDENCE/start_segment" --seconds 12
```

El helper de captura conserva su heurística histórica de exclusión de arranque:
el contador nativo fuente debe superar `ceil(segundos_host * 61) + 120`.
Una captura que no supera esa heurística permanece marcada como no verificada;
no se modifica el recibo. Se prefieren segmentos más cortos encadenados.

La búsqueda completa de HWRAM puede empezar a observar decenas de periodos
nativos después de una reanudación. Para observar un evento más temprano se
puede pasar `--ram-hint META_ANTERIOR.json`: usa solo posiciones relativas de
un mapa del mismo emulador, y vuelve a exigir las tres identidades de memoria.
Una pista incompatible no autoriza lectura de una base sin comprobar. Puede
producir cero filas; el observador actual devuelve fallo en ese caso. El MCA
del capturador sigue siendo un artefacto separado y debe inspeccionarse como
tal. Los cambios de ASLR pueden invalidar la pista; la búsqueda completa o un
checkpoint anterior permiten otra captura sin cambiar el estado fuente.

## Eventos y escenarios realmente medidos

El origen del título tiene tarea 0 `entry=0x0600528a`, tarea 1 en la espera
`PR=0x06006c0c` y byte original `0x060792a5=1`. Las imágenes del título se
vieron. `boot60` del historial anterior está cargando la demostración del campo
y no es este origen.

El inicio de la medida es la aceptación original de P1: suben `starts0` y
`selected_players=1`. También se conserva la primera muestra nativa de START.
El final es la primera espera de entrada del selector, tarea 2
`entry=0x060085e6`, `PR=0x06051bb8`, con contador positivo; su interacción se
comprueba mediante Right y el cursor original.

Los horarios de START se ajustaron al contador del bucle original para
conservar los mismos equipos `[0,15]` y el mismo `TEXTM15.DAT`. No se cambiaron
RAM ni recursos. Los tres escenarios principales cargan los mismos 11 nombres,
tamaños, LBA, destinos, SHA de origen y FNV esperados. Un primer control cap96
que elegía `TEXTM17.DAT` queda separado y falla las dos comparaciones de
equivalencia pertinentes.

| Variante | Fuente de título | Segmentos de carga | Script de inicio |
| --- | --- | --- | --- |
| B / v6 | `title_ready_video` | `title_to_selector_b14` → `title_to_selector_b_finish5` | `title_coin_start.events` |
| cap96 | `cap96_title_ready_video` | `cap96_aligned_to_selector12` → `cap96_aligned_to_selector_finish5` | `cap96_aligned_title_start.events` |
| combinado | `combined_title_ready_video` | `combined_aligned_to_selector12` → `combined_aligned_to_selector_finish5` | `combined_aligned_title_start.events` |

Los presupuestos de host no se suman para afirmar latencia. Los eventos se
comparan en el contador nativo: B 972, cap96 880, combinado 794 periodos. Los
intervalos observados son asíncronos; los JSON conservan ambos extremos de cada
bracket. Los segundos se indican únicamente como aproximación a 60 Hz.

## Generar el informe de comparación

```sh
python3 "$TWC_REPO/native_cd_r03/original_boot/diagnostics/analyze_title_transition.py" \
  --repo "$TWC_REPO" --build-dir "$TWC_BUILD" \
  --source-run "$TWC_EVIDENCE/title_ready" \
  --segment-run "$TWC_EVIDENCE/start_segment" \
  --segment-run "$TWC_EVIDENCE/finish_segment" \
  --epr /ruta/a/epr20819.24 --batch-sectors 96 \
  --cold-trace "$TWC_EVIDENCE/fresh_live.jsonl" \
  --right-acceptance "$TWC_EVIDENCE/right_acceptance.json" \
  --compare /ruta/al/baseline_verified_with_cold.json \
  --output "$TWC_EVIDENCE/comparison_nueva.json"
```

Para el primer baseline se omite `--compare` y se declara el cap 32. El cap
declarado debe aparecer realmente en un incremento de un solo lote observado;
el modelo de payload más metadatos debe cerrar con los contadores de hardware.
Se admiten varios `--cold-trace`, empezando por la traza de arranque fresco y
continuando con una reanudación neutral directamente ligada al MCA anterior.
El informe no convierte una ausencia de muestra FNV final en FNV observado.

## Informes principales de esta sesión

- `baseline_verified_with_cold.json`: 56 comprobaciones.
- `cap96_final_verified.json`: 51 comprobaciones.
- `combined_final_verified.json`: 58 comprobaciones, incluida la aceptación
  Right enlazada al estado final del selector.
- `combined_right_acceptance.json`: 12 comprobaciones del cursor original.
- `combined_confirm_acceptance.json`: 18 comprobaciones A, ventana de 51
  periodos, 9 llamadas al contador y 42 de la primera espera posterior.
- `combined_confirm_layers_acceptance.json`: otra rama explícita con 18
  comprobaciones A. `combined_A_delivery_layers.json` añade 10 comprobaciones
  y muestras nativas, privadas, SGL, pendientes y del juego; no se presenta como
  continuación de la primera rama A.

Los vídeos de 1–3 segundos y sus `frame.png` son capturas reales. Un thumbnail
negro durante cargas conserva esa clasificación: no acredita campo visible.
El nombre de un directorio no determina la escena.

La comparación se limita a Mednafen y al trabajo identificado. No mide Jo/BIOS
antes de inicializar el contador nativo, no certifica un partido completo y no
asigna una mejora temporal física a Saturn/MODE.
