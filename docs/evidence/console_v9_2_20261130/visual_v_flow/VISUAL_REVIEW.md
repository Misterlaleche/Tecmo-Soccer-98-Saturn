# Revisión visual V — capturas existentes

**Resultado:** ningún bloqueo visual material observado dentro del muestreo. No equivale a revisar todos los fotogramas ni a validar Saturn/MODE físico.

## Alcance

10 vídeos; 160 fotogramas decodificados y revisados (16 por vídeo), más los 10 endpoints PNG en mosaico. Los vídeos contienen 6113 fotogramas en total. Se revisó además v_pause/frame.png a 640×480 para texto y color. Índices, PTS y hashes completos figuran en visual_review.json.

| Captura | Observación |
|---|---|
| v_select | Título, negro de transición y TEAM SELECT con modelo de Brasil; no LOADING en las muestras. |
| v_hover | TEAM SELECT permanece visible; cursor y equipaciones Brasil/Japón cambian; sin superposición LOADING en las muestras. |
| v_confirm | Selección, 1st ROUND, negro de transición y VIEW MODE; no LOADING en las muestras. |
| v_view_hover | VIEW MODE permanece visible con cambios de lado/cámara; césped presente en la previsualización; sin superposición LOADING en las muestras. |
| v_pause | Se superponen PAUSED, RESUME y RETURN TO TITLE; césped y líneas del campo siguen visibles. Endpoint 640×480 confirma P2 Press Start amarillo dorado. |
| v_resume | El menú de pausa desaparece y vuelve el campo con césped y líneas; P2 Press Start reaparece en muestras posteriores. |
| v_p2_join | Campo 1P, Here Comes A New Challenger, transición negra y selector de dos modelos/indicadores 1P y 2P; no LOADING en las muestras. |
| v_p2_confirm | Selección 1P/2P, EXHIBITION BRAZIL VS ARGENTINA, negro y toma baja del jugador 2 contra el cielo; no LOADING en las muestras. El césped durante partido 2P no es evaluable. |
| v_attract12 | Título se desvanece y queda negro en las muestras posteriores; ningún LOADING observado. |
| v_attract20 | Negro y rótulos animados de regiones/equipos del attract; ningún LOADING observado. |

## Límites y conclusión

No se ha observado LOADING nativo ni overlay de carga en selección o vista. La pausa conserva el campo; RESUME elimina sus textos. El prompt exacto es «P2 Press Start», amarillo dorado. El césped 1P está visible. **Césped en partido 2P: fuera de alcance**: la captura termina en una toma del jugador contra el cielo. La evidencia de estado que revisan otros agentes no sustituye esta comprobación visual.

El muestreo no descarta destellos de un fotograma entre muestras. Las marcas de tiempo son posiciones dentro de MP4, no cronometraje de hardware. No se ejecutó emulador, no se modificó el repositorio y no se añadieron pruebas.

## SHA-256 de vídeos

| Captura | SHA-256 capture.mp4 |
|---|---|
| v_select | `133a638d9af77975505cac95e4c12a7d5447b6962b3a3eb131c25e4c625af225` |
| v_hover | `a8eb7892afe107167e4c17d5da86d97b246922b4486b3fa779a3671df83f7a4c` |
| v_confirm | `d428c74dfb1367b30cf07b0a6f93451957ee4d3b54645a2f344bcd81d8064b97` |
| v_view_hover | `58222765f5dac618709909962d94f04f716fd490d15caf4f53c88593bc93b8cf` |
| v_pause | `33411e06806b5ed747b79e15b14f3508f7190f2ee96c7922486f96ca7e0cb1f8` |
| v_resume | `fa125d0c8c73826bb01d6a66f80465c0c4806b7f9834c177ba1a4110fc3ad4ab` |
| v_p2_join | `40622aab15f8cdc9acc91870781d1b9e1046dcdb9047dadee29b48916cab3111` |
| v_p2_confirm | `222b559652b14369b65683932e138f80a81d79e49b302977e9889896b7317743` |
| v_attract12 | `703852d5385a56a5e85010108942e03dffcbd1849c720a62d8dfbc4c26361ef2` |
| v_attract20 | `e77dcb504c0eb03b605f2e66b4ebd7dbb9d2775c133249d05b64533a1bd67415` |
