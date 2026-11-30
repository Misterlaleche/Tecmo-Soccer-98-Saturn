# Revisión independiente final: candidato M

**Resultado: las identidades y las comprobaciones documentadas de emulador pasan.** El disco es `1b2beab775605147d1bc5f59034cb6f059aaddcf714a0339cfc5f9ffa6d725e8`. El resumen estructurado es `independent_review_m.json` y la auditoría de procedencia definitiva es `identity_m_final_independent20.json`. Los dos archivos se refieren a M; las comparaciones J/K son históricas y están identificadas como tales.

## Identidad y fuentes

La auditoría verifica exactamente **20 ejecuciones** y sus antecesores, recibos, entradas, discos antes/después, vídeos y estados. Los **19 estados del juego** conservan los bytes inicializados exactos del kernel y del runtime de M, con todos los campos de error nativo comprobados a cero. El estado restante es una **salida terminal a BIOS**; no se le atribuye continuidad de memoria del juego. Las ejecuciones sin vídeo quedan marcadas expresamente como state-only.

Se comprobaron **172 archivos del freeze y 98 fuentes consumidas**. Estas 98 fuentes también se compararon independientemente, byte a byte, con el commit publicado `2ccfc39424adfddd542f966e0fa600dd65ee89ee`; todas coinciden. Esa comprobación está en `source_m_published_identity.json`.

Las reservas de memoria permanecen en sus límites originales. El kernel termina en `06003cf4`, con **12 bytes libres** antes de `06003d00`; el runtime termina en `002f6fec`, con **20 bytes libres** antes de `002f7000`. No se ha ampliado ninguna frontera.

## Arranque y carga

La captura `m_cold35` muestra el bootstrap arcade, con barra vacía, parcial y completa y sin texto técnico de Jo Engine. El negro de inicialización SGL que permanece es de **7 frames / 0,116783 s**, frames 1054–1060. K tiene la misma medida; J tenía 16 frames. El primer panel nativo aparece en 1061 y la secuencia llega al título correcto. Los tiempos y fotogramas están en `../m_cold35/review/`.

En `m_match`, la transición VIEW→LOADING conserva **cero frames negros de preparación**, frente a los 19 de J. El panel aparece en el frame 118, inicialmente gris durante un frame y dorado desde 119. La barra avanza y se reinicia entre recursos. Al dar paso al campo quedan **dos frames visualmente muy oscuros, 652–653 / aproximadamente 0,033367 s**. Contienen algunos píxeles tenues del prompt nativo, por lo que no pasan el umbral automático de negro total; no se oculta ese fundido ni se afirma que haya desaparecido. El aviso dorado **P2 Press Start** se ve durante el saque inicial. Evidencia: `../m_match/review/`.

## Controles y BIOS

El revisor independiente de controles cerró los seis casos de un jugador y los seis de dos jugadores. Durante la pausa, **594 frames nativos** y las muestras de mando avanzan, mientras el reloj del partido, el bucle de juego, actores y tareas permanecen congelados. Reanudar restaura la marcha; volver al título deja la imagen limpia. Mantener A+B+C+Start no encadena una segunda salida a BIOS.

P2 se incorpora por la ruta nativa, ambos equipos regresan al campo y cualquiera de los dos mandos activos puede pausar y el otro reanudar. La regresión del selector se prueba con su condición real: `match_active` aún vale 1, pero el controlador de selección sigue vivo y pulsar Start no abre la pausa. No se deduce de estos casos una prueba de movimiento direccional. Los informes están en `../control_acceptance/M_CONTROLS_REVIEW.md` y `../control_acceptance/M_P2_CONTROLS_REVIEW.md`, con sus JSON y hashes enlazados en el resumen.

La película `m_bios` empieza en el título y termina en el reproductor de CD de Saturn. `../m_bios/visual_review.json` conserva los dos fotogramas observados y sus hashes. Se mantiene `resume_verified=false`; la BIOS reutiliza RAM y reinicia los contadores. El destino se confirma visualmente y por procedencia, no por una suposición sobre el PC.

## Alcance y empaquetado

La ejecución adicional `m_audio_resume`, reanudada desde `m_resume`, usa `-sound 1` y pasa las comprobaciones del estado. Es una prueba sin vídeo ni escucha de calidad: no establece fidelidad audible. La puerta de comprobación de fuentes y host contiene **40 grupos aprobados**, separados de la evidencia de ejecución nativa. No se ha realizado una prueba en Saturn/MODE físico.

El empaquetador exige ahora que la aceptación referencie el hash de la auditoría de identidad y que sus hashes de BIN, payload e inventario coincidan con el freeze. La lista required_runs debe coincidir exactamente con los 20 nombres del audit. Las comparaciones históricas pueden permanecer etiquetadas en el índice. Sus 14 pruebas pasan, incluido el rechazo de otro candidato antes de crear el ZIP.

Esta revisión no lanzó emuladores, no alteró capturas ni estados y no modificó el build congelado.
