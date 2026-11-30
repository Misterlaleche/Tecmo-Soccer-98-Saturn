# Duraciones visibles de las imágenes finales

Se analizaron los 7968 cuadros de los ocho MP4. El límite derecho de cada intervalo de PTS es exclusivo. Una diferencia negativa indica menor duración que en el vídeo de v9.3 del mismo perfil.

| Perfil | Pantalla o transición | Cuadros inclusivos | PTS de inicio y fin (s) | Cuadros | Actual (s) | v9.3 (s) | Diferencia (s) |
|---|---|---|---|---:|---:|---:|---:|
| CD | LOADING | 707–980 | 11.828483–16.399717 | 274 | 4.571234 | 3.169834 | +1.401400 |
| CD | Posterior a LOADING | 981–1277 | 16.399717–21.354667 | 297 | 4.954950 | 5.422083 | -0.467133 |
| CD | Menú → selección | 101–527 | 1.685017–8.808800 | 427 | 7.123783 | 7.45745 | -0.333667 |
| CD | VIEW → partido | 118–475 | 1.968633–7.941267 | 358 | 5.972634 | 6.339667 | -0.367033 |
| SAROO | LOADING | 707–980 | 11.828483–16.399717 | 274 | 4.571234 | 3.169834 | +1.401400 |
| SAROO | Posterior a LOADING | 981–1277 | 16.399717–21.354667 | 297 | 4.954950 | 5.422083 | -0.467133 |
| SAROO | Menú → selección | 99–525 | 1.651650–8.775433 | 427 | 7.123783 | 7.45745 | -0.333667 |
| SAROO | VIEW → partido | 124–481 | 2.068733–8.041367 | 358 | 5.972634 | 6.339667 | -0.367033 |

* CD — inicio de la primera imagen de Tecmo en el cuadro 1278, PTS 21.354667 s. Diferencia frente a la grabación anterior 0.934267 s. Detecciones de la franja derecha en el arranque: 0. Cuadros con el rótulo LOADING en los tres vídeos posteriores: 0. Equipos registrados en el MCA final del vídeo del partido: [0, 15].
* SAROO — inicio de la primera imagen de Tecmo en el cuadro 1278, PTS 21.354667 s. Diferencia frente a la grabación anterior 0.934267 s. Detecciones de la franja derecha en el arranque: 0. Cuadros con el rótulo LOADING en los tres vídeos posteriores: 0. Equipos registrados en el MCA final del vídeo del partido: [0, 13].

Se usó la definición de v9.3 para casi negro, hasta 25 píxeles de los 640 × 480 con algún canal RGB superior a 12. El título de LOADING se comparó por cuadro con el área central del fotograma AE 718. La franja derecha se comprobó con la misma máscara y umbrales que la grabación diagnóstica que la detectó en el cuadro 686 de AE. El JSON conserva también los intervalos de negro estricto, los tiempos de cada último cuadro y las identidades de las imágenes, MP4, recibos y estados.

Los vídeos de cada revisión tienen sus propios estados de origen, equipos y recepción de la entrada. La tabla compara duraciones observadas en el emulador. Las mediciones por petición y las comprobaciones byte a byte del recurso MOTION se consignan por separado.
