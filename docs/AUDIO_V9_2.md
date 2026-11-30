# Revisión de audio y recuperación de v9.2

30 de noviembre de 2026. Tecmo World Cup ’98 para Saturn.

## Resultado

**El entorno vuelve a funcionar. La ruta de audio original está integrada y los trece recursos sonoros originales están completos. Se ha comprobado salida PCM en selección, partido, pausa y reanudación en las dos imágenes exactas. No se certifica todavía la reproducción correcta de cada música, efecto o voz en todos los eventos del juego.**

No se ha cambiado código de producción durante esta revisión de audio. Las imágenes conservan las correcciones de vídeo de v9.2 y coinciden byte a byte con las previamente verificadas: V para CD/MODE y W para SAROO. La compilación SH-2 de V reproduce los cinco payloads y el manifest anteriores; W se recuperó desde sus artefactos conservados. Ambos contenedores se reconstruyeron hasta obtener sus SHA-256 históricos exactos, sin reasignar pruebas de v9.1 u otros builds.

| Variante | SHA-256 de TecmoWorldCup98.bin |
| --- | --- |
| CD/MODE V | `e1d9cde6fbc3a550cdccb54feb522ed22f6ca02f524e22c97fc35fe54a71909d` |
| SAROO W | `f7122de00b200061e7125c4063dde86909891e9795e8fe8e2ac4ade1aabc2f2b` |

Cada BIN tiene 16.595.712 bytes. El CUE de distribución referencia `TecmoWorldCup98.bin`; las carpetas de destino permanecen separadas.

## Implementación y recursos

La auditoría estática aprueba 31 condiciones. Se conservan el driver 68K `SG_DRV.DAT`, las seis parejas BIN/SEQ de los bancos 00, 03, 04, 05, 06 y 07, los mapas y el dispatcher original. Los 13 archivos suman 2.231.608 bytes y coinciden desde los chips World Cup verificados hasta las copias del CD. Los índices 01/02 no existen en el catálogo original; su ausencia no es una omisión de este port.

La comprobación posterior de los discos finales aprueba 54 condiciones, 27 por perfil: recorre los 7.056 sectores Mode1/2352, comprueba sus encabezados, obtiene una ISO idéntica a la conservada y extrae los trece recursos tanto desde esa ISO como desde los datos del BIN. Todos tienen sus nombres, tamaños y hashes originales. Permanecen sin compresión y no se ha integrado la propuesta experimental de reutilizar la memoria de audio.

El control de reset/encendido de sonido se adapta a SMPC mediante SNDOFF/SNDON, con comprobación de respuesta y errores explícitos. Los comandos de músicas y efectos siguen en la ruta original del juego. No se ha identificado un stub de éxito ficticio ni un banco original ausente en la ruta inspeccionada.

Fuentes de esta conclusión: `audio_static_audit.md/json`, `final_disc_audio_assets.md/json` y los dos recibos `final_disc_audio_assets_v.json` / `_w.json`.

## Pruebas nuevas con sonido activado

Se han creado dos cadenas nuevas desde arranque frío, manteniendo `sound=1`. Cada una contiene 14 checkpoints aceptados: título, ventana audiovisual de título, menú, selección, ventana de selección, VIEW, partido, ventana de partido, pausa, ventana de pausa, pausa sostenida, Resume, ventana tras Resume y regreso al título. Las 28 identidades y continuidades pasan contra sus discos y kernels exactos.

Las ventanas audiovisuales se graban simultáneamente en WAV y MOV. Un revisor independiente decodifica el PCM completo del MOV sin remuestreo y lo compara con todos los bytes de muestras del WAV. **Las diez comparaciones son idénticas**, con PCM16 de dos canales a 44.100 Hz. Esto valida la captura y la señal, no identifica musicalmente cada sonido.

| Ventana | CD/MODE V | SAROO W | PCM MOV = WAV |
| --- | --- | --- | --- |
| Título | 2.853 s; silencio digital | 2.719 s; silencio digital | Sí, sin diferencias |
| Selección de equipo | 3.287 s; PCM variable | 3.203 s; PCM variable | Sí, sin diferencias |
| Partido | 2.936 s; PCM variable | 3.036 s; PCM variable | Sí, sin diferencias |
| Pausa | 3.103 s; PCM variable | 3.103 s; PCM variable | Sí, sin diferencias |
| Después de Resume | 2.569 s; PCM variable | 2.653 s; PCM variable | Sí, sin diferencias |

Las duraciones son las de las grabaciones; no son medidas de carga de hardware. Los WAV de arranque incluyen la BIOS y no se utilizan para atribuir su sonido al juego. En las ventanas de título se observa silencio digital. La puerta original de demo permite comandos en los dos estados inspeccionados (`0607650e=0`, `0607652c=1`, configuración `000808fd`), y el bucle de espera del título no relanza música por sí mismo. Estos datos no demuestran qué pista debería sonar: el silencio no se marca automáticamente como avería ni como corrección musical.

La selección, partido, pausa y Resume generan PCM variable en ambas imágenes. No se han evaluado mediante escucha ni comparado con una referencia arcade todas las músicas, voces, goles, finales de partido o sonidos de dos jugadores. Los dos canales coinciden en varios fragmentos; la presencia de un archivo estéreo no se presenta como prueba de separación estéreo original. No alcanzar los raíles PCM16 tampoco descarta saturación previa en el mezclador.

Fuentes: `identity_audio_v.json`, `identity_audio_w.json`, los diez `*_av_independent_audio.json`, `title_audio_gate_observed.json` y `title_audio_context.md`.

## Pausa, reanudación y regreso

La pausa sostenida conserva 22.489138 s de PCM en CD/MODE y 22.655964 s en SAROO. En ambos casos el reloj del juego, las iteraciones del bucle, el temporizador, los actores y la tabla de tareas permanecen congelados, mientras los fotogramas y el muestreo de mandos avanzan. No hay nuevas transferencias de CD ni comandos de reset de sonido. El driver/SCSP sigue generando audio: la pausa implementada detiene el juego y deja continuar el sonido.

Start reanuda el partido, el reloj y los actores. Después de Resume vuelve a comprobarse PCM variable, con vídeo simultáneo y sin errores registrados. El menú Return to Title conduce al título, cierra la pausa y deja el tramo final del WAV en silencio digital. Los cuatro casos de control pasan en cada imagen: entrada en pausa, mantenimiento, Resume y regreso por menú.

La etiqueta histórica `sound_task` era una inferencia incorrecta: task12 apunta a salidas IOGA arcade, no acredita estado del sonido SCSP. Se conserva la evidencia histórica y se corrige su interpretación en esta revisión. Las pruebas de audio actuales usan PCM, el estado real de SCSP/68K y los contadores del puente, sin atribuirles cobertura de todos los comandos musicales.

Fuentes: `controls_audio_{v,w}_{pause-enter,pause-hold,resume,title-menu}.json`, informes independientes de pause_hold y return_title, y `audio_static_audit.md`.

## Vídeo y alcance de la entrega

Se conserva **un único LOADING inicial sustituyendo Jo Engine**. Después del handoff no existe el renderer nativo de loading: no aparece en attract, selección, VIEW ni antes del partido. El césped y las líneas son visibles en las nuevas imágenes de partido, y los menús de pausa y la reanudación se han inspeccionado visualmente en ambos perfiles. Esto no certifica la señal física de Saturn/MODE o SAROO.

La revisión visual anterior de estas mismas identidades documentó una franja blanca de un fotograma antes del primer LOADING, todavía sin causa demostrada, y negros originales de transición. No se ha presentado esta entrega como un arranque absolutamente libre de artefactos ni como una confirmación física de que desaparezca el temblor comunicado con v9.1.

La comprobación pendiente que impide decir «audio totalmente verificado» es escuchar y contrastar el repertorio y sus eventos contra el arcade, completar los casos de P2 y final de partido con sonido y confirmar la salida real de los dos dispositivos. En la ruta y los casos comprobados no se ha identificado una parte de audio pendiente de implementar que justifique alterar ahora el motor original.

## Evidencia y reproducción

Los recibos conservan sus rutas originales como procedencia y no se reescriben como si fueran nuevas capturas. Los freezes recuperados tienen inventarios nuevos, con 174 entradas cada uno, y los mismos BIN/ISO históricos. Las fechas ISO recuperadas son 2026-11-30 13:23:39 UTC para V y 13:27:40 UTC para W, con offset ISO +4 cuartos de hora; sólo se usa esa hora para reconstruir contenedores, nunca para fechar las pruebas nuevas.

El paquete completo incluye fuentes publicadas, ambos BIN/CUE, freezes, informes, WAV originales, estados nuevos y MP4 de revisión con audio AAC. Los MOV temporales sirven para la comparación PCM independiente y sus hashes quedan registrados; no se incluyen como copias adicionales en el paquete. Los MP4 son derivados para inspección, no sustituyen al WAV original para la comparación de muestras.
