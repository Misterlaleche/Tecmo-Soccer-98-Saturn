# Evidencia v9.2 — CD/MODE V y SAROO W

Este índice corresponde a los discos congelados que corrigen la publicación
del primer loader y retiran el renderer de carga nativo. La
[guía v9.2](../../CONSOLE_V9_2.md) describe comportamiento y reconstrucción.
Los resultados son de host y Mednafen; no certifican vídeo físico en Saturn.

## Identidades y alcance

| Perfil | SHA-256 del BIN | Identidad de capturas | Auditoría nativa |
| --- | --- | --- | --- |
| V, CD/MODE | `e1d9cde6fbc3a550cdccb54feb522ed22f6ca02f524e22c97fc35fe54a71909d` | [17/17 PASS](identity_v.json) | [16 estados PASS](acceptance_native_v.json) |
| W, SAROO | `f7122de00b200061e7125c4063dde86909891e9795e8fe8e2ac4ade1aabc2f2b` | [17/17 PASS](identity_w.json) | [16 estados PASS](acceptance_native_w.json) |

Ambos BIN miden 16.595.712 bytes. Se distribuyen como `TecmoWorldCup98.bin` y
`TecmoWorldCup98.cue` en carpetas distintas; los freezes conservan `game.*`.
Cada freeze verifica 174 entradas y 99 fuentes, incluidas 98 no generadas
comunes y su header derivado propio. No se reasignan recibos de N/S a V/W.

Las 17 identidades incluyen la BIOS terminal. Las 16 auditorías nativas
excluyen esa salida, porque el kernel del juego ya no está activo. Comprueban
la procedencia del estado y el vídeo nativo, no una traza de cada escritura
durante todos los fotogramas.

## Contratos y retirada del renderer

El [informe final de host](host_gate_final.json) registra **43 grupos PASS**.
También pasan seis comprobaciones de disposición/enlace por candidato. Las
auditorías de V/W comprueban la retirada del renderer y sus entradas, los cinco
punteros originales de vídeo, el bitmap apagado durante el handoff y la
preservación de los datos/importadores del campo. En el estado reservado de
32 bytes permanece la palabra de pausa activa; las otras siete quedan
en cero y no se usan como estado de carga.

El diagnóstico del código N demuestra escrituras temporales `TVMD=0` y
`BGON=1` durante el loader. Un snapshot final con registros restaurados no
excluye esas escrituras intermedias. Su conexión con el temblor y el césped
ausente comunicados en hardware sigue siendo una hipótesis; la aceptación de
v9.2 no afirma haber medido la señal física.

El verificador [audit_video_fix.py](audit_video_fix.py) conserva el método de
auditoría, y [measure_scoreboard_alignment.py](measure_scoreboard_alignment.py)
el de alineación de una región fija del marcador. Las capturas y estados
completos se conservan en el paquete de evidencia, sin incorporar ROM, BIOS,
MCA, vídeos ni imágenes de revisión a este directorio de documentación.

## Controles y BIOS

| Caso | Comportamiento comprobado | V | W |
| --- | --- | --- | --- |
| `pause-enter` | Start abre la pausa durante el partido | [PASS](controls_v_pause-enter.json) | [PASS](controls_w_pause-enter.json) |
| `resume` | Resume devuelve el control al partido | [PASS](controls_v_resume.json) | [PASS](controls_w_resume.json) |
| `title-menu` | Return to Title sale desde la pausa | [PASS](controls_v_title-menu.json) | [PASS](controls_w_title-menu.json) |
| `title-chord` | A+B+C+Start devuelve al título | [PASS](controls_v_title-chord.json) | [PASS](controls_w_title-chord.json) |
| `p2-join` | Start de P2 permite incorporarse | [PASS](controls_v_p2-join.json) | [PASS](controls_w_p2-join.json) |
| `dual-ready` | Ambos jugadores seleccionados y tarea de partido activa | [PASS](controls_v_dual-ready.json) | [PASS](controls_w_dual-ready.json) |

Tras soltar y repetir A+B+C+Start desde el título se ha inspeccionado el
reproductor de CD de Saturn en
[V](bios_visual_v.json) y [W](bios_visual_w.json). Es un destino BIOS terminal,
no una continuación del kernel. Los contratos de controles no certifican por
sí solos una imagen correcta; las revisiones visuales siguientes aportan la
evidencia complementaria.

## Arranque: primera imagen completa y única

- V: [informe visual](visual_v_cold/observations.md) y
  [datos/hashes](visual_v_cold/observations.json).
- W: [informe visual](visual_w_cold/observations.md) y
  [datos/hashes](visual_w_cold/observations.json).

En ambos, 704–706 son negros y el primer loader, 707 a 11,828483 s, contiene
todo el diseño. La barra progresa dentro de ese único diseño, que se retira
tras 992. Tecmo comienza en 1370, a 22,889533 s. Entre ambos hay 377 fotogramas
casi negros, aproximadamente 6,29 s: 375 estrictamente negros y dos con un
único píxel iluminado. No se observa el segundo loader de N.

Persiste una franja blanca derecha de un fotograma antes del loader, en 686,
a 11,478133 s. No se ha demostrado su causa ni se ha aplicado un parche
especulativo de reloj/SDK. Los tiempos son de los vídeos, no de hardware.

## Campo y alineación del marcador

| Revisión | V | W |
| --- | --- | --- |
| Campo y transición al partido | [visual_review.json](visual_v_match/visual_review.json) | [visual_review.json](visual_w_match/visual_review.json) |
| Alineación del distintivo fijo | [73 fotogramas](visual_v_match/scoreboard_vertical_alignment.json) | [67 fotogramas](visual_w_match/scoreboard_vertical_alignment.json) |

Las muestras del inicio Brasil–Corea muestran césped texturado con bandas,
línea y círculo centrales, sin zonas negras sustituyendo al campo en los
fotogramas revisados. `P2 Press Start` aparece amarillo-naranja. Se conserva
el negro original anterior al partido: 8,875533 s en V y 8,9089 s en W, sin
renderer de carga añadido.

El distintivo fijo de Brasil mantiene el mejor desplazamiento vertical en
0 px durante 73 fotogramas de V (778–850) y 67 de W (810–876), buscando entre
−8 y +8 px. La medida cubre ventanas de aproximadamente un segundo del
framebuffer normalizado. No prueba sincronía física ni todas las escenas.

## Muestreo de selección, VIEW, attract y controles

- V: [revisión visual](visual_v_flow/VISUAL_REVIEW.md) y
  [datos](visual_v_flow/visual_review.json).
- W: [revisión visual](visual_w_flow/VISUAL_REVIEW.md) y
  [datos](visual_w_flow/visual_review.json).

Se inspeccionaron 16 muestras de cada uno de diez clips y diez imágenes
finales por perfil: **160 muestras de vídeo + 10 imágenes finales**. No se
observó LOADING nativo en las muestras de selector, VIEW, attract, pausa,
Resume ni incorporación/confirmación P2. Se ven los rótulos de pausa y el
campo en pausa/Resume. El muestreo no excluye destellos aislados entre las
imágenes seleccionadas; no equivale a inspeccionar todos los fotogramas.

## Límites de aceptación

Quedan pendientes la comprobación de los BIN exactos en Saturn/MODE y SAROO,
la señal de vídeo real, las latencias físicas y una partida simultánea
completa de dos jugadores con revisión del campo durante el juego. La entrada
y confirmación de P2 están cubiertas; una franja de campo en la introducción
W no acredita el partido completo. No se valida audio audible con estas
capturas. Las identidades, los contratos y las revisiones visuales tienen
alcances distintos y se deben conservar juntos al recuperar el checkpoint.
