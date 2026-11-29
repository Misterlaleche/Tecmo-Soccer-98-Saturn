# v7 — carga del título a la selección de equipos

## Resultado y origen de la incidencia

El usuario confirma que la entrega v6 ya funciona en su Saturn y señala la
espera entre el título y el selector como el problema pendiente. Esa
[observación física](evidence/title_selection_20261129/user_hardware_feedback.json)
pertenece a la entrega anterior; no es una prueba de v7 ni aporta un tiempo
cronometrado o el modelo de consola.

El candidato v7 reduce la transición observada en Mednafen de **972 a 794
periodos nativos**, aproximadamente **16,2 a 13,2 segundos** tomando 60 Hz como
referencia. Son **178 periodos menos, un 18,3 %**. La espera sigue siendo
apreciable. Las lecturas permanecen síncronas y este cambio no elimina la
carga de recursos.

| Configuración medida | Periodos nativos | Segundos aproximados a 60 Hz | Lotes de CD | Comandos | Sectores leídos |
| --- | ---: | ---: | ---: | ---: | ---: |
| v6 entregada, lotes de 32 y una pista global | 972 | 16,2 | 72 | 1.064 | 776 |
| Control: lotes de 96 y vaciado de datos | 880 | 14,7 | 58 | 1.008 | 776 |
| v7: lo anterior y ocho pistas de directorio | 794 | 13,2 | 46 | 948 | 764 |

Las tres ejecuciones solicitan los mismos **once archivos y 1.509.120 bytes**,
con el mismo orden, LBA, destino y selección inicial `[0,15]`. Los informes
[v6](evidence/title_selection_20261129/baseline_verified_with_cold.json),
[control de 96 sectores](evidence/title_selection_20261129/cap96_final_verified.json)
y [v7](evidence/title_selection_20261129/combined_final_verified.json) conservan las
comprobaciones y las identidades exactas. Los 234 recursos fuente de las tres
imágenes son
[idénticos byte por byte](evidence/title_selection_20261129/resource_identity_comparison.json).

## Qué se modifica

### Lecturas de hasta 96 sectores

El límite de 32 era una política del controlador. El bloque CD documenta 200
sectores compartidos por 24 particiones; el total no equivale a una garantía
incondicional de espacio libre. Se elige 96 para reducir reinicios de lectura
manteniendo margen respecto al total. No se reserva otro búfer de RAM: los
sectores completos alineados van directamente al destino ya validado.

Antes de cada lote, `0x4804` borra los datos de todas las particiones conservando
filtros y conexiones. El controlador es el único propietario del CD después
del traspaso de Jo. Se mantienen PLAY finito, recuento exacto, eventos CSCT,
esperas DRDY/EHST, restauración de SR y errores acotados. La
[revisión del protocolo](evidence/title_selection_20261129/batch_review/PROTOCOL_REVIEW.md)
enlaza las fuentes Sega y distingue el margen conservador de una reserva
interna garantizada. No se añade un ajuste de velocidad: la inicialización
conservada ya selecciona la velocidad máxima de datos.

### Ocho pistas para buscar archivos

La búsqueda conserva ocho índices de sector, elegidos por los dos primeros
caracteres del nombre. Cada índice indica dónde comenzar el recorrido del
directorio; no sustituye la comprobación del nombre, del registro ISO o del
archivo. Una colisión cambia el orden del recorrido. Un fallo no actualiza la
pista y la inicialización invalida todas.

En esta transición, las lecturas unitarias de directorio bajan **32 → 20** y
los lotes de contenido **40 → 26**. La suma pasa **72 → 46**, un 36,1 % menos
de lotes; ese porcentaje no debe confundirse con la reducción temporal del
18,3 %. El [replay del lector C real](evidence/title_selection_20261129/lookup_review/iso_replay.json)
reproduce las cuentas de v6 sobre su ISO y compara los destinos y sus guardas.
Las alternativas de hash probadas resultaron peores y
[se descartaron](evidence/title_selection_20261129/lookup_review/hash_followup/HASH_FOLLOWUP.md).

## Cómo se mide

Cada imagen se inicia por separado. El punto de partida es el título original
visible y esperando START; el estado anterior denominado `boot60` ya cargaba
una demostración y queda excluido de este denominador.

El intervalo comienza cuando el juego acepta P1 y termina cuando la tarea
original del selector alcanza su espera de entrada con temporizador positivo.
La captura posterior de Right verifica que ese selector responde. Se comparan
contadores nativos y tareas originales, no la duración solicitada al proceso
del emulador. Los estados finales se contrastan con su propio kernel, disco,
parches y recibos de continuidad.

El observador solo lee RAM del proceso; no escribe en el juego, no modifica
estados ni pausa el emulador. Sus instantáneas no son atómicas: los periodos y
los límites observados son mediciones aproximadas. Los segundos indicados son
una conversión a 60 Hz y **no son tiempos medidos en Saturn físico**.

La temporización de la pulsación se ajusta únicamente para reproducir la
misma carga de recursos y el mismo rival. Un control que eligió otro rival
fue conservado y
[rechazado por las comprobaciones de carga y equipos](evidence/title_selection_20261129/cap96_wrong_opponent_negative.json).
No se editaron posiciones, equipos o memoria para forzar la comparación.

Los FNV de los archivos completados se contrastan cuando el observador los
captura. Los informes identifican las muestras ausentes. El lector ordinario
calcula y registra FNV, pero no lo compara por sí mismo con una tabla esperada;
por ello no se afirma haber observado once hashes de destino en todas las
ejecuciones. La igualdad de los recursos fuente y la secuencia solicitada se
verifican por separado.

### Coste antes del título

Las pistas nuevas añaden nueve lecturas de directorio durante la inicialización
nativa. Los lotes mayores compensan nueve lotes de contenido: v6 y v7 usan
44 lotes antes del título, pero v7 lee 510 sectores frente a 501. El trazado
observado alcanza la espera del título alrededor de **seis periodos más tarde**
en v7, aproximadamente **0,1 segundos**. Esta diferencia se declara junto a la
mejora posterior; no se atribuye una aceleración universal a la caché. El
contador nativo excluye el tiempo previo de BIOS y del lanzador Jo.

## Integridad, memoria y verificación

KERNEL inicializado mide **9.192 bytes** y el residente termina en
`0x06003cf4`, con **12 bytes libres**. Se conservan la reserva
`0x06000d00..0x06003d00`, la ventana privada `0x06003d00..0x06004000` y el
informe v5/208. «v7» identifica la entrega, no una nueva versión del ABI.
Los cambios de dirección del código y de sus datos se reflejan en los parches
generados y en TRANSFER; un estado v6 no puede reutilizarse con esta imagen.

La [revisión independiente](evidence/title_selection_20261129/independent_review/REVIEW.md)
reproduce las exportaciones ELF, los 62 parches declarados de PROGRAM y los
234 recursos. Sus pruebas de host pasan **542 condiciones de protocolo,
115 de lectura y 68 de directorio**, con comprobaciones de memoria y de
comportamiento indefinido. El conjunto general de fuentes y contratos pasa
[19 grupos](evidence/title_selection_20261129/source_gate_final.json).

Los controles negativos comprueban que el vaciado anterior no libera una
partición heredada y que una sola pista global no conserva dos familias
alternadas. La capacidad del destino, las colas parciales, los límites LBA,
los fallos de transporte y los nombres/directorios inválidos permanecen
cubiertos. Las pruebas de host no establecen tiempos de un dispositivo físico.

## Controles y llegada al campo

La [navegación Right](evidence/title_selection_20261129/combined_right_acceptance.json)
pasa 12 condiciones: cambia el cursor y el equipo original y conserva el
crédito y el inicio. La
[confirmación A](evidence/title_selection_20261129/combined_confirm_acceptance.json)
pasa 18 condiciones sobre estados enlazados. La tarea abandona su espera sin
confirmar y entra en la primera espera posterior a confirmar; el intervalo
de 51 periodos es menor que las 985 llamadas mínimas que faltaban para agotar
el temporizador. La cota de 20 del verificador nuevo procede del inicializador
original comprobado, sin alterar el verificador histórico de cota 10.

Otra rama de la misma selección conserva
[diez condiciones de entrega A](evidence/title_selection_20261129/combined_A_delivery_layers.json)
desde la muestra nativa hasta las entradas privadas, el flanco pendiente, el
snapshot del juego y su confirmación. La
[revisión independiente del combinado](evidence/title_selection_20261129/independent_review/COMBINED_REVIEW.md)
reproduce la transición, Right, A y la aritmética del temporizador.

La [captura final del campo](evidence/title_selection_20261129/combined_field_video_diagnostic.json)
muestra Japón–Estados Unidos, 0–0 y reloj 90, con el marcador humano 1 en el
saque inicial. Durante el vídeo avanzan 119 periodos nativos y 119 vueltas del
motor, sin nuevas lecturas/comandos de CD ni error. El actor humano 10 está
todavía en la espera original del saque. Esto acredita llegada visible al
campo y progreso del motor en esa ventana, **no un partido completo ni todas
las acciones durante juego activo**. Las capturas negras anteriores se
conservan como cargas intermedias y no se usan como prueba de campo visible.

El [índice de la sesión](evidence/title_selection_20261129/measurement_artifact_index_v2.json)
clasifica las 31 capturas nuevas, incluidos controles rechazados y observadores
sin muestras. El respaldo añade el antecesor v6 `csct_cache_boot60`, hasta
32 estados distintos. Los informes válidos no convierten esas exclusiones en
éxitos. La [revalidación desde otra ubicación](evidence/title_selection_20261129/relocated_recheck/verification.json)
repite las comprobaciones de las tres mediciones y de A con las lecturas de
las raíces temporales originales denegadas.

## Identidad y recuperación

| Imagen | SHA-256 de `game.bin` |
| --- | --- |
| v6 de referencia | `fabd1bc77da8c3883618a3815b25e87b80a7ba3e4cbb460dfb060f3df2ed8608` |
| Control de 96 sectores | `a8e1af5a5d1469cf0f8bbee0f142904b53096fc74f58a464c5d0a89cd8be3466` |
| v7 combinada | `66d46cf3baf13e7c1397d2a7976631232a3c0b34f6f32b1a412cb2300e98fba6` |

KERNEL v7:
`6cde91f25de8bbc3b0bccde8cb43703297745f712369d19581215aeba6424426`.
Los [metadatos congelados](evidence/title_selection_20261129/build_combined/frozen_identity.json)
se refieren a los archivos exactos del respaldo, incluidos los binarios que
no se versionan en Git. Conserva cada estado con su propia imagen, ELF y
manifiesto. La receta y los nombres de entrega están en
[RECUPERAR.md](RECUPERAR.md).
