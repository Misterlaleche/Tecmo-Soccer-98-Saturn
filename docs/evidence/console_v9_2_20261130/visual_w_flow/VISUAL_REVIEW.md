# Revisión visual W — capturas existentes

**Resultado:** ningún bloqueo visual material observado dentro del muestreo. No equivale a revisar todos los fotogramas ni a validar Saturn/MODE físico.

## Alcance

10 vídeos; 160 fotogramas decodificados y revisados (16 por vídeo), más los 10 endpoints PNG en mosaico. Los vídeos contienen 6181 fotogramas en total. Se revisaron además w_pause/frame.png y w_p2_confirm/frame.png a 640×480. Índices, PTS y hashes completos figuran en visual_review.json.

| Captura | Observación |
|---|---|
| w_select | Título, negro de transición y TEAM SELECT con modelo de Brasil; no LOADING en las muestras. |
| w_hover | TEAM SELECT permanece visible; cursor y equipaciones Brasil/Japón cambian; sin superposición LOADING en las muestras. |
| w_confirm | Selección, 1st ROUND, negro de transición y VIEW MODE; no LOADING en las muestras. |
| w_view_hover | VIEW MODE permanece visible con cambios de lado/cámara; césped presente en la previsualización; sin superposición LOADING en las muestras. |
| w_pause | Se superponen PAUSED, RESUME y RETURN TO TITLE; césped y líneas del campo siguen visibles. Endpoint 640×480 confirma P2 Press Start amarillo dorado. |
| w_resume | El menú de pausa desaparece y vuelve el campo con césped y líneas; P2 Press Start reaparece en muestras posteriores. |
| w_p2_join | Campo 1P, Here Comes A New Challenger, transición negra y selector de dos modelos/indicadores 1P y 2P; no LOADING en las muestras. |
| w_p2_confirm | Selección 1P/2P, EXHIBITION BRAZIL VS ARGENTINA, negro y toma baja del jugador 2. La última muestra y el endpoint muestran una franja de césped bajo jugador y estadio. No LOADING en las muestras; no abarca partido 2P completo. |
| w_attract12 | Título y negro de transición en las muestras posteriores; ningún LOADING observado. |
| w_attract20 | Negro y rótulos animados de regiones/equipos del attract; ningún LOADING observado. |

## Límites y conclusión

No se ha observado LOADING nativo ni overlay de carga en selección o vista. La pausa conserva el campo; RESUME elimina sus textos. El prompt exacto es «P2 Press Start», amarillo dorado. El césped 1P está visible. **2P: sólo introducción**; una franja de césped aparece en la última muestra y en el endpoint del jugador 2. No se ha revisado un partido 2P completo.

El muestreo no descarta destellos de un fotograma entre muestras. Las marcas de tiempo son posiciones dentro de MP4, no cronometraje de hardware. No se ejecutó emulador, no se modificó el repositorio y no se añadieron pruebas.

## SHA-256 de vídeos

| Captura | SHA-256 capture.mp4 |
|---|---|
| w_select | `b18c5709c6bf4059f2be64be364e206f73fe717e237ebd686b98b982fc5af2b8` |
| w_hover | `5582c8696fca81c7bda28eb9c0b7529b32b51f30db0972de09d8770470ef58d3` |
| w_confirm | `9ba0300c838252efa5ab4823e7d6af88f5a35b0f5dd49927c4ebc202900df0b3` |
| w_view_hover | `a222dd00925da4038ed6cb9bb411a0f8001f93d8863a76b93b8d9000c999cc90` |
| w_pause | `c5fb37622d507a913f5545370f89f3934c68e22e25182ce9c47894b443b4c1b9` |
| w_resume | `eb539f1a767346d7e7e5f63120c79e255fd5adb777a3101d70955ebb31ce4e51` |
| w_p2_join | `c81ef90822a4c1c53b5d1517c4cb2619508b76890776a85247eb0dce47923230` |
| w_p2_confirm | `e3ae1eb6398d4ccc45ce470e46fbde38013fdfa698f88a0a18d2c69379e6e3d5` |
| w_attract12 | `87db2b2e2e24e4bdfdcbe9eef31e71210f7b2b3276908c306aec006e60727a30` |
| w_attract20 | `514f35504d88732de566b312a991cde46e7181250c5240c758564e8cf98a07cd` |
