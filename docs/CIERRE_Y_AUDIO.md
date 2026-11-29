# Arranque temporal, cierre de tiempos y audio capturado

## Resultado observado

La imagen nueva parte de un arranque completo en `run26`. Se acepta una moneda y START, y `run26_confirm_a` confirma Brasil con A antes del timeout mediante 17 comprobaciones específicas. `run28_video` muestra Brasil–Corea, 0–0 y reloj 77; `run30_video` muestra el resultado 0–1.

Después del cierre, `run33` y `run33_video` vuelven al campo de demostración con **INSERT COIN(S), CREDIT 0**. Conservan 138 lecturas completas, 133 ajustes RTC, fase activa y error cero. El ciclo observado incluye arranque, crédito/START, confirmación de Brasil, partido, resultado 0–1, cierre y demostración.

La continuación directa `run31_video` → `run32` cruza el cierre del tiempo de P1 y el de sesión. El estado final conserva 118 lecturas completas, 113 ajustes RTC, fase 4, error cero y ningún servicio terminal. Los 9.060 bytes inicializados del kernel coinciden con el build. La fase 4 corresponde a una operación de carga en curso; no se interpreta como una pantalla estable ni como una parada.

| Magnitud | Antes: `run31_video` | Después: `run32` |
|---|---:|---:|
| Reloj canónico | 28.224 | 31.827 |
| Interrupciones / muestras correctas | 28.145 / 28.145 | 31.737 / 31.737 |
| Muestras rechazadas por ocupado | 0 | 0 |
| Lecturas completas | 96 | 118 |
| Marca de inicio de P1 / sesión | 7.506 / 7.506 | 7.506 / 7.506 |
| Máximo, mínimo y total de P1 | 0 | 21.180 cada uno |
| Duración de sesión / acumulado global | 0 / 0 | 21.186 / 21.186 |
| Inicios P1 / P2; continuaciones | 1 / 0; 0 | 1 / 0; 0 |

El verificador comprueba que el estado previo es la fuente exacta de esa continuación, que conserva el mismo disco y que sus duraciones eran cero. Pasa 20 comprobaciones de integridad y seis expectativas solicitadas, además de las comprobaciones generales del residente y de continuidad RTC. Una segunda revisión independiente de los bytes reales pasa 23 comprobaciones: contrasta las cuatro duraciones modificadas, los timestamps intactos, el checksum del bloque de puntuaciones y el progreso posterior.

La suma de la marca 7.506 y la duración de P1 permite reconstruir un reloj de cierre de 28.686. Para la sesión, el valor reconstruido es 28.692. Son **inferencias condicionadas por ese único intervalo y su baseline de ceros**, no valores guardados en una traza de llamadas. Ambos quedan dentro de la continuación y antes del reloj final 31.827. No se convierten estas unidades de reloj en segundos ni se exige igualdad con el reloj de captura.

Las solicitudes anteriores de cierre en `run30` y `run31` fueron anticipadas: cada informe conserva 20 comprobaciones de integridad aprobadas y cuatro expectativas de cierre no satisfechas. No se presentan como cierres aprobados ni como un fallo del motor.

La evidencia está en `native_cd_r03/original_boot/evidence/run32/full_timing_close.json`. El [índice del perfil completo](evidence/full_timing_run_index.json) conserva las 17 capturas y sus relaciones de continuación. El inspector reproducible y sus límites están en `native_cd_r03/boot_analysis/native_backup/timing_full_inspection/`. La revisión adicional se reproduce con `verify_run32_closure.py` y se conserva en `runtime_run32_independent_closure.json` dentro de ese directorio. La llamada antigua de `run25` sigue conservada como parada esperada del disco anterior.

## Qué cambia en el arranque

Solo la inicialización que se ejecuta una vez se mueve a memoria temporal. El programa y todos los servicios que siguen activos conservan su espacio original o residente.

| Elemento | Ubicación / tamaño | Función |
|---|---|---|
| Transición | `0x002ff000`, 84 bytes | Copia el programa y salta a la entrada residente |
| Cuerpo de inicialización temporal | `0x002ff054`, 452 bytes | Inicializa los servicios y salta sin retorno a `0x06004000` |
| TRANSFER completo | `0x002ff000..0x002ff218`, 536 bytes | Archivo validado por tamaño y FNV antes de tomar el control |
| Trampolín residente | `0x06000d00`, 12 bytes | Conserva la entrada y dirige al cuerpo temporal |
| Kernel inicializado | 9.060 bytes | Código y datos residentes exportados |
| Fin total del residente | `0x06003c60` | Incluye estado; deja 160 bytes antes de `0x06003d00` |
| Ventana privada ST-V | `0x06003d00..0x06004000` | Servicios y estado; frontera sin cambios |
| Informe | v4, 208 bytes, `0x06003064` | Mismo formato y retención exclusiva de START |

Mover 452 bytes y conservar un stub de 12 recupera 440 bytes. El tiempo completo añade 320 respecto al subconjunto anterior; el margen final crece de 40 a 160 bytes. Las cantidades de imagen inicializada y asignación residente total son medidas distintas.

Se enlaza un único ELF con regiones de memoria separadas. El build exporta `.text/.data` y `.transfer` por separado; no genera un binario plano que atraviese el hueco entre LWRAM y HWRAM. Comprueba los bytes de cada sección, el salto, los límites y el prefijo de transición antes de preparar el CD.

El cargador instala primero KERNEL desde su staging temporal; después prepara el programa completo y carga TRANSFER. La pila privada queda debajo de TRANSFER. Antes de copiar y saltar se desactivan las interrupciones y los motores DMA/esclavo pertinentes. La inicialización termina con un salto sin retorno al programa original. Ningún servicio posterior apunta a TRANSFER, de modo que esa página deja de ser necesaria tras el traspaso. No se amplía el kernel hacia la BIOS ni hacia el programa.

## Servicio completo `0x688`

| Selector | Operación implementada |
|---|---|
| `0x00` | Guardar la marca de inicio de sesión |
| `0x10 / 0x11` | Guardar la marca de inicio de P1 / P2 |
| `0x20 / 0x21` | Acumular el intervalo de P1 / P2 y actualizar máximo/mínimo |
| `0x01` | Acumular el intervalo de sesión en el registro seleccionado y el total global |

Todas las operaciones usan `TwcStvFrameState.clock_counter`. Los campos de estadísticas están empaquetados y no alineados para cargas SH-2 de 32 bits; el acceso sigue siendo big-endian por bytes. Se conserva la regla original sobre el bit 31 al acumular, que no equivale a una saturación unsigned genérica.

El slot y los selectores se validan. La ruta de error restaura el comando R4, PR, SP y R8 antes de saltar al stub de trampa `0x688`. Los contadores opcionales de inicios/continuaciones del registro de estadísticas no se rellenan a partir de los diagnósticos de entrada. Los valores cero de esos campos no contradicen el único START aceptado por el motor.

`--timing-full` exige respaldo nativo y es incompatible con `--timing-begin`. `--transient-boot` conserva la ruta antigua cuando se omite; la aserción de límites rechaza cualquier combinación que no quepa. La configuración completa actual necesita el espacio recuperado. Los 62 parches declarados y los 234 recursos se vuelven a validar con las direcciones de este build.

## Identidades de la imagen ejecutada

| Artefacto | SHA-256 |
|---|---|
| BIN | `65a49777bb5012ba475318fac1f314c86d289f8469f52a9a380d7af95f5344cf` |
| Kernel | `37156de7313be88cc4c46a7cd00377aa17152ff4a026bb27f503efae3431bf41` |
| TRANSFER | `ae36fed6a2103eb7af84fc687d724e2423a4ab8d80b03da7753b33ef6d338072` |
| PROGRAM.BIN | `b1ac9777ea75d3e53ae74c8858ef0fef784a6072d837fc66847b61ed323ae20c` |
| Manifiesto del payload | `e71e7c7d97b5c2aaa534cf30819d86b0d7af50c85deabfa493642a88aae110d1` |

Las marcas de tiempo del ISO pueden cambiar al reconstruir. Los hashes anteriores identifican la imagen que acompañó las capturas; no sustituyen la verificación de los payloads de una reconstrucción nueva.

La integración pasa 17 pruebas de opciones/exportación, cinco comprobaciones de compatibilidad de perfiles antiguos y nueve verificaciones del disco, sin diagnósticos de compilador. La revisión independiente del resultado enlazado pasa 26 comprobaciones; el modelo del wrapper real pasa 128 casos. Estos resultados están separados de la ejecución fresca y de la comparación de estados de cierre.

## Audio: señal observada y alcance

`run28_audio` es una continuación neutral breve del estado de partido, con audio habilitado expresamente. La utilidad `native_cd_r03/tools/capture_audio_resume.py` usa el destino SDL dummy del host y registra PCM en WAV; no altera la imagen ni introduce entradas de mando. La identidad del disco, BIOS, estado fuente y continuación se comprueba. La revisión independiente pasa 20 condiciones en `native_cd_r03/boot_analysis/rtc_guard/audio_capture/run28_audio_independent_review.json`.

| Medida del WAV | Resultado |
|---|---:|
| Formato | PCM16, dos canales |
| Frecuencia | 44.100 Hz |
| Muestras por canal | 72.102 |
| Duración | 1,634965986 s |
| Muestras no nulas por canal | 71.919 |
| Pico absoluto normalizado | 0,84375 |
| Muestras a escala completa | 0 |
| Ventanas de 100 ms con señal | 17 / 17 |
| Diferencia de duración WAV/MOV | 0 muestras |
| Igualdad PCM WAV/MOV | Todos los bytes iguales después de convertir únicamente endian |
| Canales izquierdo / derecho | Idénticos; no se acredita separación estéreo |

SHA-256 del WAV: `060343d8e274430a8389e2e797abb945879c0f1e45ef35b502f96fdf13637a45`. La señal se clasifica como `varying_pcm`; no es silencio digital ni una constante distinta de cero. La revisión independiente también comparó el PCM completo de WAV y MOV, convirtiendo únicamente el orden de bytes de la pista PCM16 big-endian del MOV. Todos los bytes coinciden; el SHA-256 PCM común es `1966fc2fb07e0776edb842e81b6cb873cb22c96c1c4d38893cef31b9eb12b9b6`. Los dos canales son idénticos; el formato de dos canales no demuestra separación estéreo.

Esto acredita PCM producido durante la continuación emulada. No evalúa la corrección musical, voces, efectos, sincronización de una sesión entera con sonido habilitado o salida en Saturn físico. No tener muestras en los límites de PCM16 tampoco demuestra ausencia de recorte anterior en el mezclador emulado. Las capturas habituales de estado/vídeo siguen usando sonido desactivado; esta prueba de audio se conserva por separado.

El MP4 de vista es una conversión a H.264 y AAC para reproducir el clip con sonido. El audio AAC usa compresión con pérdida: la igualdad PCM exacta corresponde únicamente a los originales WAV/MOV. El contenedor del MP4 redondea su punto final dos unidades de 44.100 Hz (45,351 microsegundos) por la lista de edición a 1.000 Hz; la tabla de medios, descontado el priming, conserva las 72.102 muestras de origen. La revisión `native_cd_r03/boot_analysis/rtc_guard/audio_capture/run28_aac_preview_review.json` pasa 13 comprobaciones y explica ese redondeo sin alterar los originales.

## Límites y continuación

El respaldo de puntuaciones y configuración sigue siendo volátil. P2, continuaciones y sesiones repetidas necesitan capturas propias. Las pruebas de un movimiento y una acción humana proceden del checkpoint anterior y no cubren todas las acciones ni todos los modos.

El ejecutable mantiene START como único flanco retenido durante CD. El prototipo A/B/C permanece aislado; no se ha incorporado a este build. Las pulsaciones de esos botones pueden perderse durante una lectura síncrona. Una futura integración deberá conservar su cambio explícito de formato y sus límites de eventos fusionados y entrega en el contexto siguiente.

El siguiente trabajo parte del estado realmente observado tras el cierre, conserva esta imagen y sus pruebas, y sigue cualquier dependencia nueva sin reemplazar un servicio desconocido por un éxito simulado. La prueba en Saturn/MODE físico y la persistencia quedan pendientes.
