# Revisión visual de V: publicación inicial completa

BIN verificado: `e1d9cde6fbc3a550cdccb54feb522ed22f6ca02f524e22c97fc35fe54a71909d`.

MP4 verificado: `4578bfc3c8e4babaae3a60cdd811d88425886a18d8078dac66c811248f97cd2c`.

## Resultado

**El primer cuadro visible del loading ya contiene el diseño completo.** Es el cuadro 707, a 11.828483 s: título, LOADING grande amarillo/naranja, marco de barra vacío, PLEASE WAIT y líneas decorativas. Se inspeccionó ese PNG a tamaño completo y en la hoja de límites.

Los cuadros 704, 705 y 706 son negros. Por tanto, ya no se ven el fondo vacío ni las líneas parciales que aparecían en 704/705 de T2. El diseño permanece único hasta 992 (16.583233 s); la barra avanza hasta llenarse. No reaparece el segundo loading sobre negro que había en N.

## Transición a Tecmo

Entre 993 y 1369 hay 377 cuadros visualmente negros, desde 16.599917 s hasta 22.889533 s (6.289616 s). La métrica exacta es 375 cuadros estrictamente negros y dos con un único píxel iluminado (1063/1064); no se debe describir el intervalo entero como negro absoluto.

El cuadro 1370, a 22.889533 s, contiene el primer contorno del logo Tecmo. Después aparece el logo y el mensaje P1 Press Start. La hoja principal cubre 11–24 s.

## Destello anterior al loading: pendiente

Persiste un cuadro con franja blanca a la derecha: 686, a 11.478133 s, duración aproximada 16.7 ms. Su área blanca es x582..639, y16..463 en la salida normalizada 640×480. El cuadro es idéntico píxel a píxel al 686 de T2: hash RGB `6cd31624e48f7ee6732472bfbed605b552c96919cb40d31fcd8687cfa58669c2`.

Este destello aparece antes del loading y queda documentado como una fase temprana pendiente de correlacionar. No se atribuye su causa al clock o a una instrucción concreta. No se aplicó un preblank adicional ni se modificó el SDK para ocultarlo sin prueba.

## Archivos

- `observations.json`: identidad, criterios, tiempos, excepciones de un píxel y correspondencia de PNGs a cuadros exactos.
- `contact.png`: muestras cada 0.5 s entre 11 y 24 s.
- `boundaries/contact.png`: cuadros 685, 686, 687, 704, 705, 706, 707, 708, 992, 993, 1369, 1370.
- `boundaries/selected_07.png`: cuadro 707 sin rótulos añadidos, primer loading visible completo.
- `frame_metrics.csv` y `video_metrics.json`: medición de los 2074 cuadros decodificados.

## Límites

Se revisó únicamente la captura existente; no se ejecutó emulador ni se editó producción. Es evidencia del framebuffer de Mednafen normalizado a 640×480 y no una medición de sincronía eléctrica de Saturn/MODE. Esta revisión tampoco valida césped, partido, pausa o P2.
