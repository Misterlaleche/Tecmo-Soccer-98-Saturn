# Revisión visual AF — SAROO

**El primer LOADING aparece completo; no se observa otro LOADING durante selección, VIEW o entrada al partido. El campo conserva césped y líneas, y la insignia fija del marcador mantiene desplazamiento vertical de 0 píxeles en los 78 fotogramas medidos.** La salida grabada termina visualmente en el reproductor de CD de Saturn.

Revisor: ChatGPT, agente independiente `/root/loading_review`; el endpoint BIOS tuvo además revisión delegada a `/root/loading_review/af_bios_visual`. Fecha: 30 de noviembre de 2026. BIN AF: `a0f4113cb75a5980f7d590414344a3d4b89c9f17aafa15ac5d3d566bace590ce`. Se analizaron exclusivamente vídeos existentes; no se ejecutó Mednafen ni un build y no se modificaron los originales ni sus recibos.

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

El LOADING permanece visible **190 fotogramas, 3,169834 s**. En el primer cuadro ya aparecen título, letras amarillo/naranja, marco de barra, PLEASE WAIT y líneas decorativas; la barra avanza hasta llenarse. El tramo posterior dura **325 fotogramas casi negros, 5,422083 s**. Son 323 cuadros estrictamente negros según el umbral y dos, 967/968, con un único píxel iluminado. No debe describirse todo el tramo como negro absoluto. Estas fronteras coinciden con AE, aunque son vídeos e identidades distintos.

Persiste la franja blanca derecha previa al LOADING en el fotograma **686**, a 11,478133 s, durante aproximadamente 16,7 ms. Su hash RGB `6cd31624e48f7ee6732472bfbed605b552c96919cb40d31fcd8687cfa58669c2` coincide exactamente con el documentado en v9.2 y observado en AE. No es otra pantalla de carga; su causa sigue sin establecerse.

Evidencia visual: `af_cold_video/boundaries_contact.png` y los PNG individuales de las fronteras. El hash del vídeo es `ffe3be0c1c5360657a27f8253c76a631d32f296aacb50558502f319766d4c445`.

## Transiciones y ausencia de LOADING nativo

Se revisaron las hojas de límites y las escenas antes/después de cada negro. Además, se comparó la región de letras del LOADING conocido contra **todos los fotogramas**. Sólo hay una coincidencia continua: el tramo 707–896 del arranque. No hay coincidencias en los **2.346 cuadros** de las tres transiciones nativas ni en BIOS. Este detector identifica ese diseño en esa posición; no equivale a reconocer por OCR cualquier texto posible. La inspección visual y los intervalos íntegros de negro complementan el detector.

| Clip | Negro estricto, cuadros inclusive | Duración | Observación visual |
| --- | --- | ---: | --- |
| Menú → selección | 100–545, 446 cuadros | 7,440767 s | Fundido del menú, negro, selector con jugador y copa. Con tolerancia de hasta 25 píxeles: 99–545, 447 cuadros / 7,457450 s. |
| Selección → VS | 230–281, 52 cuadros | 0,867533 s | Se conservan confirmación, animación y cartel VS. Casi negro: 229–281, 53 cuadros / 0,884217 s. |
| VS → VIEW | 392–583, 192 cuadros | 3,203200 s | VIEW aparece con campo y controles de vista. Estricto y casi negro coinciden. |
| VIEW → partido | 125–503, 379 cuadros | 6,322983 s | Sigue la presentación normal de cámara y el saque inicial. Casi negro: 124–503, **380 cuadros / 6,339667 s**. |

Umbral: negro estricto significa que todos los componentes RGB son ≤12. Casi negro admite como máximo 25 píxeles con algún componente >12. Las hojas están en `af_select_video/`, `af_view_video/` y `af_match_video/`.

## Campo y marcador

El partido observado es **Brasil–Estados Unidos**. Hay textura fina de césped, bandas claras/oscuras, línea central y círculo central continuos durante las muestras de presentación y saque. No se observan regiones negras sustituyendo al suelo. El texto P2 Press Start conserva el amarillo/naranja.

El marcador comienza a entrar en 614; la insignia BRA está completa desde **615**. Se midió esa insignia en 615–692, **78 cuadros**, usando el mismo ROI `[58,30,90,32]` y búsqueda de desplazamiento vertical ±8 píxeles del script histórico. En todos los cuadros el mejor desplazamiento es **0 píxeles**. El peor error medio RGB del ajuste es 6,86875 y la separación mínima respecto al segundo mejor ajuste es 19,96887: no hay empate ambiguo de alineación.

La cámara/fondo todavía se acomodan durante parte de ese tramo; el objeto medido es la insignia fija del HUD. El resultado demuestra estabilidad de esa insignia en esa ventana de vídeo normalizado, no sincronismo eléctrico ni ausencia de problemas durante un partido entero. Detalle por cuadro: `scoreboard_alignment.json`. El cuadro parcial 614 se conserva en `scoreboard_start_partial_00614.png`; el 615 está en `af_match_video/frame_00615.png`.

## Comparación histórica con v9.2 W SAROO

La referencia de este perfil es `docs/evidence/console_v9_2_20261130/visual_w_match/video_metrics.json`: vídeo `d72573341e275823fc239a1c17e220788fa1f9ac4461c62a6c9290fbe52b1dbb`. Su informe histórico describe Brasil–Corea; AF muestra Brasil–Estados Unidos. **No se ha vuelto a decodificar ese vídeo histórico en esta revisión.**

Con la misma definición de casi negro, la referencia v9.2 W tiene **534 cuadros / 8,908900 s**, y AF **380 / 6,339667 s**: diferencia observada de **154 cuadros / 2,569233 s**, aproximadamente **28,84 %**. Son rivales, grabaciones, estados de origen y ejecuciones distintos; no acredita las mismas entradas, reloj ni ruta completa y no permite atribuir todo el cambio a una sola optimización ni extrapolar a Saturn/SAROO físicos.

La referencia v9.2 **V CD/MODE** usada para AE tiene **532** cuadros casi negros; pertenece a otra captura y perfil. AE y AF miden ahora 380 cuadros casi negros, pero sus rivales y ejecuciones diferentes no establecen por sí solos igualdad de rendimiento entre perfiles. En la comparación **v9.2 V → AE** sí coincide el rival visible Brasil–Corea; allí la limitación relevante es la de grabaciones, linajes y ejecuciones diferentes.

## Endpoint BIOS

Se inspeccionaron los cuadros exactos **0** y **348** de `af_bios/capture.mp4`: título Tecmo World Cup98 al inicio y reproductor de CD Saturn al final, con TRACKS 1, TIME 01:40 y Start Application. El MP4 tiene SHA-256 `5c129dc02eafc0d17a10ac01443fa5db6abcd4a894bc9b09dac9d5ee04a8d746`.

El archivo **`bios_visual_review.json` está listo para `verify_chain.py`**, con clave `af_bios` y todos los campos requeridos. Se verificaron los campos obligatorios y las rutas/hashes mediante las funciones reales de comprobación del validador; la aceptación de la cadena completa corresponde a la ejecución del validador por root. Los extractos se guardaron en la subcarpeta nueva autorizada `/tmp/tecmo-v93-runs/af_bios/review_frames/`:

| Imagen | Cuadro / PTS | SHA-256 del PNG |
| --- | --- | --- |
| `initial_title.png` | 0 / 0 s | `18dbc55d9dbc11ee61bbdd27f8caee6d3a9ba787b1eb852ccff7ff80a666e672` |
| `final_bios.png` | 348 / 5,833333 s | `67b68d69fe4346929e0660797f4122af316f14b9c215037448bc53b94cb7c00e` |

No se afirma continuidad de memoria ni counters del juego después del reset de BIOS.

## Integridad y entregables de análisis

Se decodificaron **4.367 cuadros de cinco vídeos**. Cada hash RGB coincide con las métricas previas y cada MP4 coincide con su recibo. Se volvieron a verificar cue, imágenes de entrada y sus inventarios antes/después contra el freeze de AF. Los originales y `run.json` permanecen intactos.

- `visual_review.json`: conclusiones, identidades, alcance y comparación histórica.
- `visual_metrics.json` y los CSV por clip: medición completa, intervalos y correspondencia de PNGs.
- `scoreboard_alignment.json`: ajuste por cuadro del marcador; `scoreboard_probe.json` conserva el intervalo previo sin aceptar como estable.
- `bios_visual_review.json`: aceptación visual formal del endpoint para `verify_chain`.
- `analyze_visual_af.py`, `finalize_review.py` y `analysis.log`: receta y salida del análisis.

Esta revisión cubre arranque, las transiciones grabadas, la presentación/saque y el endpoint BIOS del binario **AF SAROO**, mediante vídeos del emulador. No sustituye una partida completa, otras vistas/estadios, controles no visibles aquí, el cierre de la cadena de capturas ni una prueba física.
