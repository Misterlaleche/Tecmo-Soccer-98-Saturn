# Ampliación de la reducción de cargas — 30 de noviembre de 2026

## Solicitud y objetivo

Continuar la mejora v9.3 recuperada y todavía no entregada, reducir de forma adicional las esperas de arranque, selección y preparación del partido, conservar el arreglo del audio de la demo y entregar las dos imágenes CD/MODE y SAROO verificadas. El usuario ha autorizado implementar y publicar los checkpoints de código. El checkpoint de partida es `ee69ea8d067e82644ea250226f0c9de2ac742662`.

## Global Constraints

- LOADING sólo durante el arranque Jo; ninguna nueva pantalla de carga durante el juego o el attract.
- Conservar el motor, los importadores, las texturas, la sincronía, el audio original, los controles de pausa y regreso y las diferencias de perfil CD/MODE y SAROO.
- Guardas de identidad del EPR, preimágenes, límites de memoria y comprobación del contenido final. Nunca relajar los límites del linker para hacer caber una mejora.
- El kernel termina antes de `0x06003d00`; el runtime ocupa como máximo `0x002f6648..0x002f7000`. No introducir un buffer persistente sin prueba de propiedad.
- Conservar PROGRAM.BIN crudo para los lectores originales por offset. Recursos auxiliares derivados sólo de los archivos aportados y nunca en Git.
- Comparar discos congelados con la misma ruta, entradas y reloj nativo. Separar tiempos de transición, negro real, sectores y esperas de presentación. No extrapolar segundos de un ratio de compresión.
- Un emulador y una compilación que escriba artefactos compartidos a la vez, bajo control de /root. Los implementadores ejecutan pruebas de host y dejan la compilación de imágenes a /root.
- Los binarios finales se llaman TecmoWorldCup98.bin y TecmoWorldCup98.cue en carpetas de perfil separadas. Ninguna afirmación de prueba física sin hardware real.

## Diseño y decisiones

Se conservan los cambios v9.3 del banco SE06 y del bucle nativo de demo. La siguiente ampliación reduce transporte, primero con recursos cuyo contenido completo se puede restaurar y comprobar. El arranque dispone de Jo LZ; el runtime ya dispone de TWZ1. Se reutilizan esos decodificadores en sus dominios actuales. Las lecturas parciales de MOTION se habilitarán únicamente si se confirma su propiedad en la solicitud real y se comprueba cada tramo residente antes de escribir.

Decisión: la autorización continuada permite implementar y evaluar estas opciones sin otra pregunta de aprobación. Una opción que no mejore el tiempo o no quepa con seguridad se descarta y se registra; no se entrega por reducir sólo el tamaño.

### Task 1: Transporte comprimido del programa de arranque

**Archivos:** main.c, un helper de mastering de arranque bajo console/, build_original.py y las pruebas específicas de bootstrap/manifiesto necesarias, todos bajo native_cd_r03/original_boot.

Generar BOOTPG.BIN con el formato JOLZ ya soportado por el SDK Jo suministrado, a partir del PROGRAM.BIN final ya parcheado. Conservar PROGRAM.BIN byte a byte. Validar round-trip y registrar ambas identidades. Sólo habilitar el auxiliar en el perfil console con compresión; una compilación cruda posterior elimina auxiliares obsoletos. La API jo_fs_open expone el tamaño lógico; load_exact debe seguir comprobando el tamaño y FNV originales y mostrar progreso lógico real. Usar jo_fs_set_read_sector_count(16) al abrir el programa comprimido si la API y el heap lo permiten, restaurando el valor previo en todas las salidas. No modificar el SDK. Verificar la propiedad del buffer y el heap antes de habilitarlo.

Añadir una prueba que falle antes de implementar para el contrato de mastering/identidad y los errores relevantes (no pruebas que sólo busquen nombres nuevos). Adaptar registro y congelación de artefactos auxiliares: los metadatos deben permitir demostrar qué entrada se comprimió. /root compilará y medirá el arranque frente al baseline v9.3 recuperado. Si JOLZ resulta más lento, ajustar el lote dentro de la API o descartar la ruta sin afirmar un ahorro.

### Task 2: Tablas ACCT y CAPA comprimidas

**Archivos:** adapters/twc_game_adapters.c, console/pack_assets.py o helper separado de auxiliares, build_original.py y pruebas de mastering/lectura, bajo original_boot.

ACCT deriva del EPR verificado en [0xa0000,0xd8000), 229376 bytes, FNV 38d4533c; CAPA deriva de [0xc0000,0xc8000), 32768 bytes. Mantener staging 0x00200000, importadores 0x0603fec0/0x06040044 y hashes auditados. No sustituir por ACTI_TBL.DAT. Empaquetar con TWZ1 y comprobar round-trip. La ruta comprimida debe usar el decoder existente, límites y FNV del destino completo; la ruta sin compresión conserva lectura cruda por offset. Resolver espacio con el mapa existente, sin ampliar reservas. Registrar auxiliares fuera del catálogo original de 234 recursos. Probar bytes/guardas y errores reales. /root medirá tabla y transición completa.

Interfaz concretada tras el perfilado: un auxiliar privado STREAMS.BIN con ISO versión1, compuesto por substreams TWZ1 a offsets múltiplos de2048 (ACCT índice0 y CAPA índice1). Preparar binario, header de constantes y JSON antes de compilar; instalar en CD y cotejar con los dos spans del PROGRAM final tras prepare_payload. Conservar el archivo crudo. Cada entrada del header registra offset, stored_bytes, raw_bytes y FNV. El helper nativo `void twc_transport_unpack(unsigned index, void *destination)` valida índice, tamaño total de archivo, rango, tamaño lógico y FNV esperado devuelto por el decoder; hace fallar la ejecución mediante la ruta de error existente si alguna condición falla. El consumidor conserva su comprobación FNV final del destino. No reservar un buffer nuevo. En el perfil comprimido, la entrada0 de fast_names pasa de PROGRAM.BIN a STREAMS.BIN; el perfil crudo conserva PROGRAM.BIN, y los índices de kits no cambian. Así se evita una búsqueda adicional de directorio y no crece la tabla/cueva de nombres. El helper y sus constantes pueden usar el runtime existente si caben. La función load_table conserva sus contadores y el importer; la llamada al helper sustituye sólo la rama de lectura física. Los mismos auxiliares podrán ampliarse en Task3 sin cambiar la interfaz. La generación y limpieza incluyen los temporales propios y una entrada metadata verificable en el manifiesto y freeze. El build debe seguir declarando éxito sólo tras validar todos los auxiliares contra el ISO.

### Task 3: Reposición parcial de MOTION con guardas

**Condición previa:** capturar al entrar en la segunda solicitud de MOTION, después de ACCT, ambos tramos residentes y verificar el candidato contra el recurso exacto. No basta un estado previo de VIEW.

Restaurar [0,0x38000) y [0x67800,0x74800); conservar sólo tras hash [0x38000,0x67800) y [0x74800,0x85ab8). Mantener nombre/caller/kind/destino/tamaño/capacidad exactos. Ante cualquier precondición falsa, lectura completa sin escrituras previas. Tras reposición, FNV completo y mismo importer. Auxiliar con substreams auditados y offsets alineados; no buffers grandes nuevos. La primera carga sigue siendo completa. Sólo incorporar si cabe y ahorra tiempo medido. Las rutas P2, cambio de equipo, timeout y regreso deben seguir siendo correctas, por hit probado o fallback completo. /root reserva esta tarea hasta disponer de la medición previa.

Precondición cerrada para la ruta AA recuperado [0,15]: snapshot en frame3210, después de ACCT y antes del primer GETDEL de MOTION, dos lecturas LWRAM idénticas y contadores físicos inmóviles. Evidencia en tecmo-v93-work/next_optimization/backend_review/MOTION_PROBE_RUN.md y aa_recovered_prewrite. AD restaura la misma entrada ACCT en el mismo rango y no escribe en las guardas.

Contrato exacto de fuente MOTION: 547512 bytes, SHA256 fa90cc203f727ecca1c07508625c7da18f264bff9b349896569dfbd7d508a24e, FNV b3b80281. Extender STREAMS con índice2 para [0,0x38000), raw229376/FNV2d4ac117, e índice3 para [0x67800,0x74800), raw53248/FNVed52836d. Mantener índices0/1 y sus spans originales. Los dos hashes residentes obligatorios son f693f265 para194560bytes desde00238000 y904ba7b3 para70328bytes desde00274800. Una comprobación rápida previa del word00238000==32ffecfa evita recorrer194KB al cargar por primera vez: TEXGM deja04300430 allí. Esta huella no reemplaza ninguno de los hashes completos.

La función `unsigned twc_motion_reuse(volatile TwcFsRecord *record, unsigned capacity)` sólo admite nombre exacto MOTION.DAT con NUL, kind1, caller060078b2, destino00200000, tamaño físico466312 y capacidad al menos547512, después de lookup normal y sólo si el fichero tiene marca TWZ1. Tras verificar ambas guardas llama a twc_transport_unpack(2,00200000) y (3,00267800), actualiza file_bytes lógico y devuelve b3b80281. En cualquier miss previo no cambia memoria ni el registro. Los fallos posteriores usan el fault existente. El lector evita sólo la lectura/unpack completos y ejecuta su FNV final y comparación ordinarios antes de completar la petición. Mantener LBA de catálogo en el registro lógico; documentar que los contadores CD describen el transporte físico y nunca marcar lba0, que significa ausencia de E/S en el cache de audio. Soportar tanto perfil comprimido con kit-cache como sin él; el perfil crudo queda intacto.

Espacio AD: kernel84bytes libres, runtime220. Compartir la función FNV completa ya enlazada entre kernel, prefijo SE06 y guardas MOTION permite retirar la copia inline especializada del prefijo, manteniendo el orden de las dos verificaciones independientes de SE06. No cambiar algoritmo, accesos volátiles, cotas ni restauración del halfword. Un solo wrapper externo noinline en runtime, cuyo nombre/ubicación deben actualizarse de forma coherente en linker y pruebas que extraen código. Si aun así no cabe, informar el mapa, no ampliar límites. Los tests deben cubrir hit con expansión y FNV final exactos, ambas guardas corruptas, fingerprint/caller/nombre/size/capacity/kind falsos sin escrituras ni E/S, fallos de transporte y corrupción que llega a la comprobación completa, más la regresión SE06 y el lector comprimido/crudo. Root compila y mide.

### Task 4: Esperas de confirmación y validación final

Auditar las dos esperas nativas de 60 frames que rodean la confirmación de equipos. Si ambas son retenciones de presentación, reducirlas de forma simétrica con preimagen exacta y sin saltar inicializaciones ni reducir el tiempo para elegir. Conservar la pantalla VS legible y el temporizador de selección. Cuantificar este cambio separado del transporte.

Ruling tras auditar48scripts: los textos nacionales son gráficos pero las llamadas paralelas arrancan animaciones y un efecto5 cuya duración completa no se ha comprobado. Conservar por ahora las cuatro esperas60; no cortar audio/animación para contabilizar un ahorro de lectura. El informe de esa decisión se conserva en CONFIRMATION_WAITS_AUDIO.md.

Experimento adicional acotado: elevar el lote del lector de96a128sectores. El manual original Sega ST-162-062094, §§5.3.2,8.2.5(5.9),8.2.6(6.1), documenta el pool compartido de200sectores y el reinicio de datos de todas las particiones. El lector existente es su único dueño y ya reinicia todas antes de cada PLAY finito;128 mantiene72sectores de margen y permite dos lotes para los bancos205/228 que antes exigían tres. No cambia el scratch2048, la longitud exacta de escritura ni la política de interrupciones/errores. Usar el modelo existente de registros para comprobar128, restos, carrera del último sector y limpieza de particiones heredadas; medir en juego y conservar sólo si el tiempo mejora. Fuente primaria: https://antime.kapsi.fi/sega/files/ST-162-062094.pdf . No afirmar compatibilidad física comprobada.

Reconstruir y congelar CD/MODE y SAROO. Verificar arranque, título, selector, VIEW, partido, texturas, ausencia de nuevos loaders/parpadeos, controles afectados y demo completa con sonido hasta su final natural. Mantener los silencios de enlace que siga detectando el análisis como limitación explícita. Revisar cambios completos, publicar código y evidencia compacta, generar dos parejas BIN/CUE y paquete completo reproducible. Guardar entregables y presentar tiempos observados con su alcance.

## Estado final

- Tasks 1–3 completadas, revisadas y medidas: BOOTPG, ACCT/CAPA y reutilización
  MOTION con guardas completas. Producción cerrada en `988662b`; lotes de
  128 sectores integrados en `d774544`.
- Task 4 completada en software: esperas de 60 cuadros conservadas por decisión
  documentada; freezes AE/AF propios, identidad 27/20, siete controles por
  perfil, vídeo y demos largas con auditoría independiente. Datos y límites en
  [CONSOLE_V9_3](../CONSOLE_V9_3.md) y su índice de evidencia.
- LOADING final: 190 cuadros / 3,169834 s; negro posterior: 325 / 5,422083 s.
  Los 337 cuadros corresponden sólo al experimento previo AA/AC.
- Gate oficial: 52/52. Búsqueda adicional: 213/220 pruebas correctas; siete
  errores por fixture histórico ausente documentados. No ocultar esos resultados.
- Entrega de dos BIN/CUE y recuperación preparada con los freezes exactos.
  Publicación de código en GitHub bloqueada por revisión automática de
  autorización; no se ha eludido el bloqueo. Se proporciona bundle incremental
  y parche desde la base publicada, junto a evidencia raw por separado.
- Hardware físico, audio exhaustivo y partido completo de dos jugadores
  permanecen pendientes.
