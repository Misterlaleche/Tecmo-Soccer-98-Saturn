# Revisión visual AE — CD/MODE

**El primer LOADING aparece completo, no se observa otro LOADING durante selección/VIEW/entrada al partido, y el campo conserva césped y líneas.** La insignia fija del marcador mantiene desplazamiento vertical de 0 píxeles en los 71 fotogramas medidos. La salida por combinación termina visualmente en el reproductor de CD de Saturn.

Revisor: ChatGPT, agente independiente `/root/loading_review`. Fecha: 30 de noviembre de 2026. BIN AE: `cad7f87c6b5b7abaa1ac6e604b328d482ed09e2851d5768b66a44a6a0e65f247`. Se analizaron exclusivamente vídeos existentes; no se ejecutó Mednafen ni un build y no se modificaron los originales ni sus recibos.

## Arranque: límites exactos

Los índices son base cero. Los tiempos se obtienen del PTS decodificado del MP4; no se deducen del frame rate medio, que incluye cambios de cadencia durante el arranque.

| Frontera | Fotograma | PTS de la grabación |
| --- | ---: | ---: |
| Negro inmediatamente anterior al LOADING | 706 | 11,811800 s |
| Primer LOADING, diseño completo | 707 | 11,828483 s |
| Último LOADING | 896 | 14,981633 s |
| Primer cuadro tras su retirada | 897 | 14,998317 s |
| Último cuadro casi negro antes de Tecmo | 1221 | 20,403717 s |
| Primer contorno tenue de Tecmo | 1222 | 20,420400 s |

El LOADING permanece visible **190 fotogramas, 3,169834 s**. En el primer cuadro ya aparecen título, letras amarillo/naranja, marco de barra, PLEASE WAIT y líneas decorativas; la barra avanza hasta llenarse. El tramo posterior dura **325 fotogramas casi negros, 5,422083 s**. Son 323 cuadros estrictamente negros según el umbral y dos, 967/968, con un único píxel iluminado. No debe describirse todo el tramo como negro absoluto.

Persiste la franja blanca derecha previa al LOADING en el fotograma **686**, a 11,478133 s, durante aproximadamente 16,7 ms. Su hash RGB `6cd31624e48f7ee6732472bfbed605b552c96919cb40d31fcd8687cfa58669c2` es exactamente el documentado en v9.2 para ese mismo cuadro. No es una segunda pantalla de carga; su causa sigue sin establecerse.

Evidencia visual: `ae_cold_video/boundaries_contact.png` y los PNG individuales de las fronteras. El hash del vídeo es `87d54c3d359ea70e19564bfede052886ead72f5dfb51e9328ad3d4b4c05f045e`.

## Transiciones y ausencia de LOADING nativo

Se revisaron las hojas de límites y las escenas antes/después de cada negro. Además, se comparó la región de letras del LOADING conocido contra **todos los fotogramas**. Sólo hay una coincidencia continua: el tramo 707–896 del arranque. No hay coincidencias en los 2.328 cuadros de las tres transiciones nativas ni en BIOS. Este detector identifica ese diseño en esa posición; no equivale a reconocer por OCR cualquier texto posible. La inspección visual y los intervalos íntegros de negro complementan el detector.

| Clip | Negro estricto, cuadros inclusive | Duración | Observación visual |
| --- | --- | ---: | --- |
| Menú → selección | 110–553, 444 cuadros | 7,407400 s | Fundido del menú, negro, selector con jugador y copa. Con tolerancia de hasta 25 píxeles: 108–554, 447 cuadros / 7,457450 s. |
| Selección → VS | 223–277, 55 cuadros | 0,917584 s | Se conservan confirmación, animación y cartel VS. |
| VS → VIEW | 388–578, 191 cuadros | 3,186517 s | VIEW aparece con campo y controles de vista. |
| VIEW → partido | 114–493, 380 cuadros | 6,339667 s | Sigue la presentación normal de cámara y el saque inicial. Estricto y casi negro coinciden aquí. |

Umbral: negro estricto significa que todos los componentes RGB son ≤12. Casi negro admite como máximo 25 píxeles con algún componente >12. Las hojas están en `ae_select_video/`, `ae_view_video/` y `ae_match_video/`.

## Campo y marcador

El partido observado es **Brasil–Corea**. Hay textura fina de césped, bandas claras/oscuras, línea central y círculo central continuos durante las muestras de presentación y saque. No se observan regiones negras sustituyendo al suelo. El texto P2 Press Start conserva el amarillo/naranja.

El marcador comienza a entrar en 604; la insignia BRA está completa desde **605**. Se midió esa insignia en 605–675, **71 cuadros**, usando el mismo ROI `[58,30,90,32]` y búsqueda de desplazamiento vertical ±8 píxeles del script histórico. En todos los cuadros el mejor desplazamiento es **0 píxeles**. El peor error medio RGB del ajuste es 6,5502 y la separación mínima respecto al segundo mejor ajuste es 20,1922: no hay empate ambiguo de alineación.

La cámara/fondo todavía se acomodan durante parte de ese tramo; el objeto medido es la insignia fija del HUD. El resultado demuestra estabilidad de esa insignia en esa ventana de vídeo normalizado, no sincronismo eléctrico ni ausencia de problemas durante un partido entero. Detalle por cuadro: `scoreboard_alignment.json`. Los cuadros 604/605 extraídos para revisar el comienzo están en `scoreboard_start_01.png` y `scoreboard_start_02.png`.

## Comparación histórica con v9.2 V

La referencia correcta es `docs/evidence/console_v9_2_20261130/visual_v_match/video_metrics.json`: vídeo `5400d625c741e4629abddce5c7f2d1bb02dd6fabbec9f5efb3366057f3d7bb02`. Su informe histórico describe también Brasil–Corea. **No se ha vuelto a decodificar ese vídeo histórico en esta revisión.**

Con la misma definición de casi negro, la referencia v9.2 V tiene **532 cuadros / 8,875533 s**, y AE **380 / 6,339667 s**: diferencia observada de **152 cuadros / 2,535866 s**, aproximadamente 28,57 %. Es una comparación entre grabaciones, estados de origen y ejecuciones diferentes. Que el emparejamiento visible coincida no acredita las mismas entradas, reloj ni ruta completa, y no permite atribuir todo el cambio a una sola optimización ni extrapolar a Saturn físico.

El resumen separado `analysis_video/baseline_match_video` corresponde a otra captura y registra 533 cuadros estrictos / 534 casi negros. No se ha usado como si fuera la referencia v9.2 V de 532.

## Endpoint BIOS

Se inspeccionaron los cuadros exactos **0** y **346** de `ae_bios/capture.mp4`: título Tecmo World Cup98 al inicio y reproductor de CD Saturn al final, con TRACKS1, TIME01:40 y Start Application. El MP4 tiene SHA-256 `3816477edbe21283f20c19c3277d36bfe667da195ad12e9f38f015f65826922c`.

El archivo **`bios_visual_review.json` está listo para `verify_chain.py`**, con clave `ae_bios` y todos los campos requeridos. Los extractos se guardaron en la subcarpeta nueva autorizada `/tmp/tecmo-v93-runs/ae_bios/review_frames/`; los hashes y rutas exactos están en el JSON. No se afirma continuidad de memoria/counters del juego después del reset de BIOS.

## Integridad y entregables de análisis

Se decodificaron **4.348 cuadros de cinco vídeos**. Cada hash RGB coincide con las métricas previas y cada MP4 coincide con su recibo. Se volvieron a verificar cue, imágenes de entrada y sus inventarios antes/después. Los originales y `run.json` permanecen intactos.

- `visual_review.json`: conclusiones, identidades, alcance y comparación histórica.
- `visual_metrics.json` y los CSV por clip: medición completa, intervalos y correspondencia de PNGs.
- `scoreboard_alignment.json`: ajuste por cuadro del marcador; `scoreboard_probe.json` conserva el intervalo previo sin aceptar como estable.
- `bios_visual_review.json`: aceptación visual formal del endpoint para `verify_chain`.
- `analyze_visual_ae.py`, `finalize_review.py` y `analysis.log`: receta y salida del análisis.

Esta revisión cubre arranque, las transiciones grabadas, la presentación/saque y el endpoint BIOS de **AE CD/MODE**. No sustituye una partida completa, otras vistas/estadios, controles no visibles aquí, la revisión propia de AF/SAROO ni una prueba física.
