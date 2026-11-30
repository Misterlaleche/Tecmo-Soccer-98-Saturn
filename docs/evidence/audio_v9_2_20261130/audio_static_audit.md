# Auditoría estática de audio — Tecmo World Cup ’98 v9.2

Fecha: 30 de noviembre de 2026. Revisión de producción: `07d16567375ada339507222336e38b8f75857dfa`.

## Dictamen

**La ruta original de audio está conservada e integrada: controlador 68K, datos de sonido, lectura de recursos, memoria SCSP y adaptación de encendido/apagado al Saturn. No se ha identificado un recurso de audio original ausente ni un sustituto que devuelva éxito ficticio en la ruta inspeccionada. Sin embargo, no existe evidencia suficiente para afirmar que todas las músicas, efectos y voces estén completamente verificados.**

La comprobación nueva pasa **31 condiciones estáticas**. Los **13 recursos originales**, que suman **2.231.608 bytes**, coinciden byte a byte entre los chips verificados, la exportación y el directorio de CD de la copia SAROO sobreviviente. Esto acredita integridad y presencia de implementación, no reproducción correcta de todos los eventos sonoros.

Además, se ha encontrado un problema concreto en la interpretación de informes anteriores: el campo `sound_task` identifica una tarea de salida arcade IOGA, no demuestra estado de reproducción SCSP. Esa etiqueta no debe utilizarse para certificar restauración del audio después de una pausa.

### Alcance exacto de esta revisión

Se han leído las instrucciones de `AGENTS.md`, `docs/ESTADO.md`, `docs/RECUPERAR.md`, `docs/ARQUITECTURA.md`, los documentos de cierre de audio y las fuentes pertinentes. No se ha compilado, arrancado emulador, escuchado audio ni modificado producción. No se ha usado como evidencia disponible el antiguo `/tmp/tecmo-v92-final`, perdido al recuperar el entorno.

Los archivos compilados y las copias de recursos se han comprobado en `/workspace/scratch/2f91e6fc1137/tecmo-audio-v92/survivor_w`. El manifest identifica el objetivo **SAROO**. Los ocho archivos de producción relevantes contrastados coinciden exactamente con sus copias en ese snapshot. Los BIN/CUE finales requieren su propia comprobación de empaquetado; este informe no atribuye su identidad a una imagen aún no inspeccionada.

El archivo heredado `source_inputs.json` confirma las tres fuentes del puente de sonido, pero no es un inventario exhaustivo de las fuentes finales: omite varios archivos propios y conserva un hash anterior del handoff modificado para v9.2. No se ha utilizado como prueba de identidad completa de compilación. Las comprobaciones de ELF, hashes de PROGRAM/KERNEL y comparación de fuentes de este informe se enumeran por separado.

El archivo `audio_static_audit.json` contiene todos los hashes, condiciones y direcciones, incluidas las identidades de los cuatro chips fuente y de PROGRAM/KERNEL. `static_checks_passed=true` tiene ese alcance limitado. `audible_output_evaluated=false` y `all_music_effects_voices_verified=false` son deliberados.

## 1. Recursos: inventario completo frente al catálogo original

| Recurso | Bytes | SHA-256 |
|---|---:|---|
| SG_DRV.DAT | 23.920 | `5e7f7b6b2275afaffe351267fbd382a949b12250a6feabfb36f53b030b2d3000` |
| SE_00.SEQ | 2.580 | `df17c5fd92d44d5d4aa87049ac2fb859d66e2c96ebff937e9684823349270e9a` |
| SE_00.BIN | 465.000 | `d45a3dad019d5e7af5e7c6df7f51e4bb78beb60f91a6b7c4a3277109ead14038` |
| SE_03.SEQ | 112 | `dbaa394d7c58731781ae72e1ad4af17a92497b0cbc2f7868f8544a644bf1f4d1` |
| SE_03.BIN | 68.028 | `e0b32fc93215ea83047738dfc630b0b16cef136c89ac1ae39f03625ac3c2be72` |
| SE_04.SEQ | 364 | `6175bc396ba9ec43d544e5b559938360ecfd1d57e1c7e9001a748aecc0a6029f` |
| SE_04.BIN | 393.828 | `be672f072cce5a681b7e68f010ff2268f4b5bf4a57a9256970d05ac83a834865` |
| SE_05.SEQ | 10.072 | `6c77375ae13bec5ba5759e88b36b7ba6b8f6ca23eccb875f9beddc0df28f067b` |
| SE_05.BIN | 398.936 | `ea520e1e048450941d822afab3caeadea7e6b180072ccbc54277a71a02b0b6a9` |
| SE_06.SEQ | 688 | `3611c2a0ced3ecec20a81b2c0987c06fb56e876647708345b2f7b8c8844e9efc` |
| SE_06.BIN | 418.364 | `bf3cde9260c23f44447f22055944085ed06decff927c286a771dd839780c4342` |
| SE_07.SEQ | 6.868 | `b12ab7cd59bcd3f76a14c15c8d4af0aef273b46349ae812837cd13aae6fd1f11` |
| SE_07.BIN | 442.848 | `d4711dfec8800848ee41f95e710a1e84a3308d5663f026c55356d8539e3293fc` |

Cada fila se ha comparado con su tramo original en el sistema de archivos reconstruido de los cuatro chips, con `native_cd_r03/assets/filesystem`, con el directorio `survivor_w/cd` y con los hashes del catálogo, del exportador y del manifest del payload. La verificación de los chips comprueba tamaño, CRC32 y SHA-1 antes de reconstruir el orden de bytes de CPU. El programa fuente es World Cup `epr20819.24`, SHA-256 `01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c`.

Los recursos se conservan **raw, ISO versión 1**. No entran en `RAM_ASSETS`, la lista de recursos gráficos comprimibles de `console/pack_assets.py:17`. No se han recodificado muestras ni eliminado secuencias. Los nombres BIN/SEQ no proporcionan por sí solos un listado semántico de canciones, voces o efectos: la presencia de los trece archivos no equivale a haber escuchado cada contenido.

El catálogo original no contiene SE_01, SE_02, SE_08 ni SE_09. El dispatcher original conserva casos numéricos 0..9, pero las trece llamadas directas localizadas a `06009884` seleccionan 0, 4, 5, 6 o 7. Todas conservan sus bytes originales y disponen de recursos. El banco 3 también está presente. No se ha demostrado una llamada a un archivo ausente; tampoco se presenta esta búsqueda de llamadas directas como una prueba exhaustiva de toda llamada indirecta posible.

Fuentes: `intake_r02/catalog/catalog.json`; `native_cd_r03/asset_tools/export_assets.py:39` y `:140`; `native_cd_r03/assets/filesystem/catalog_manifest.json`; `survivor_w/payload_manifest.json`; resultados nuevos del JSON adjunto.

## 2. Controlador 68K, SCSP y comandos

### Ruta conservada

La función original en `06009884` carga `SG_DRV.DAT` en `0028c000` y llama al inicializador original en `0605d450`. El archivo conserva su vector 68K de pila `0000a000` y su vector inicial de ejecución `00001000`, dentro del controlador de 23.920 bytes. La auditoría de preimágenes confirma que la inicialización original copia el controlador a `25a00000..25a05d70`, prepara sus áreas de trabajo y mantiene sus esperas DMA.

Para el perfil 6, usado por selección y VIEW, el banco se carga en `25a0b000` y la secuencia en `25a7123a`. El mapa original conserva 418.362 bytes de banco nativo y 688 bytes de secuencia. El archivo BIN tiene dos bytes finales de relleno más que ese tamaño nativo; la secuencia sobrescribe esos dos bytes por diseño original. El cambio posterior del FNV de todo el BIN de `78ab7ea1` a `fe0f5c8b` no demuestra corrupción: es consecuencia de ese solapamiento nativo de dos bytes.

Se han comparado con el EPR original los tramos del dispatcher y sus literales, los mapas/nombres de perfiles, las primitivas DMA y el inicializador con sus primitivas adyacentes. Solo se encuentran en esa última región las modificaciones esperadas del puente y la relocalización de la sombra ST-V. Los diez contratos de preimagen del análisis del reset/perfil 6 pasan con el EPR y los recursos actuales. Esos contratos pertenecen a una propuesta de reutilización de audio **no integrada**; se usan aquí exclusivamente como validación de los bytes originales.

Fuentes: `console/audit_audio_reuse.py:10`; `console/contracts/audio_reuse.json`; `console/AUDIO_REUSE.md`; EPR original y PROGRAM comprobados en el JSON.

### Adaptación al Saturn

El juego original manejaba el reset de sonido con el bit 4 de ST-V PDR2. En el port:

| Entrada original | Comando Saturn | Comportamiento |
|---|---:|---|
| Bit 4 activado | SNDOFF, 7 | Espera SMPC, envía comando, comprueba terminación y respuesta |
| Bit 4 desactivado | SNDON, 6 | Mismo protocolo, con comando 6 |

Los dos `MOV.B` originales en `0605d464` y `0605d4fe` se sustituyen por `JSR R1`; sus escrituras existentes de sombra permanecen en los delay slots. El puntero de `0605d614` resuelve al puente residente compilado. La sombra original `2600065b` se relocaliza a `26003d5b`.

El puente ensamblador conserva los registros volátiles utilizados, PR, SR, MACH y MACL. La función C tiene tres errores explícitos: espera anterior agotada, espera posterior agotada o respuesta distinta del comando. Cualquiera detiene la ejecución con un código registrado. No devuelve un éxito inventado. El handoff también ejecuta SNDOFF y comprueba su respuesta antes de que el inicializador original vuelva a disponer del sonido.

El ELF sobreviviente contiene `_twc_sound_port_bridge`, `_twc_sound_port_command` y `_twc_wait_smpc`; los símbolos de la propuesta `audio_reuse` no aparecen. Los únicos servicios deliberadamente atrapados que quedan en el manifest son `630` y `688`, correspondientes al rechazo RTC y a comandos de temporización no admitidos. No se ha encontrado un stub de audio dentro de la adaptación inspeccionada.

**Los comandos 6 y 7 son el control de habilitación/reset, no el inventario de canciones o efectos.** El protocolo musical y de efectos sigue dentro del driver original y de sus funciones originales. No se ha realizado una ingeniería inversa exhaustiva de todos los comandos internos 68K, ni una cobertura dinámica de todos sus consumidores. Conservarlos no basta para certificar que cada evento del juego llega correctamente a ellos en todas las transiciones.

Fuentes: `adapters/twc_game_adapters.c:19`; `adapters/twc_sound_port.s:5`; `common/twc_smpc.c:4`; `handoff/twc_retail_handoff.c:17`; `prepare_payload.py:461`; `adapters/adapter_contract.json`.

## 3. Lecturas, integridad y limitaciones de memoria

`kernel.c:224` admite destinos de lectura en la ventana SCSP de 512 KiB y rechaza registros, huecos y desbordamientos de capacidad. `kernel.c:358` rechaza los contenedores gráficos comprimidos si el destino es SCSP o VDP. Los archivos de audio permanecen fuera de esa ruta de expansión.

Hay una precisión relevante: **una lectura raw de audio registra el FNV de destino, pero no lo compara automáticamente con un FNV esperado del catálogo**. `read_file` empieza con `expected=0`; el esperado solo se obtiene del contenedor comprimido o de una entrada de caché. La comparación condicional de `kernel.c:397` no impone un hash de catálogo a todos los recursos raw. Por tanto, la integridad acreditada aquí procede de los chips, las copias y los manifests, y en ejecución requiere inspeccionar los registros de lectura o el contenido de memoria. No es correcto afirmar que cada carga de audio se autentica contra su archivo fuente automáticamente.

Esto no demuestra un fallo de lectura ni obliga a añadir un mecanismo nuevo. Sí limita lo que se puede deducir de un simple `result=0` en un registro de CD. No se han alterado estas reglas durante la auditoría.

## 4. Pausa, Resume y vuelta al título

`console_controls.c:124` mantiene el menú de pausa dentro del scheduler, con espera de VBlank y lectura de mandos. Restaura su puerta de reloj y el guard RTC al salir. No envía SNDOFF, no recarga el driver y no guarda/restaura un snapshot de 68K o SCSP. La reproducción ya lanzada en el procesador de sonido no queda congelada por una orden explícita de pausa de audio en esta función.

En consecuencia, el código implementa la pausa de juego, pero no define aquí una política explícita de “congelar música”, “silenciar” o “reiniciar música”. La reproducción puede continuar independientemente del scheduler SH2; el resultado audible, el final de una voz ya iniciada y la recuperación tras una pausa larga requieren una prueba con sonido. Esta observación no se presenta como un defecto reproducido.

`request_title` conserva las tareas 12 y 13, elimina las demás y ejecuta la limpieza/transición originales en una nueva tarea. Los informes de controles anteriores comprueban retorno y continuidad de estado, pero no demuestran por sí solos que se haya detenido correctamente cada voz o que haya empezado el tema correcto del título.

### Hallazgo: etiqueta `sound_task` incorrecta o no sustentada

`diagnostics/verify_console_controls.py:109` etiqueta `task(12)` como `sound_task`. Los informes v9.2 registran su entrada como `060532f8`. Se ha inspeccionado el código original `060532f8..06053488`: usa `20400011` y `20400009`, procesa tablas/secuencias de salida y escribe el puerto IOGA. Los extractos locales del driver ST-V sitúan esa región en el controlador de E/S arcade y muestran una salida PE conectada a `m_billboard->write`. No hay accesos SCSP ni llamadas al puente SNDON/SNDOFF en el cuerpo examinado.

Por ello, **que el campo histórico `sound_task` o su pila no cambie no verifica la conservación de una tarea de sonido**. La denominación del comentario de `request_title` también excede la evidencia inspeccionada. Debe evitarse esa inferencia al interpretar los resultados existentes. La lectura del PC 68K, del hash de RAM SCSP y del informe SMPC son evidencias diferentes, cuyo significado debe evaluarse por separado.

Se ha dejado producción intacta, tal como exigía el encargo. Este es un problema de etiqueta/interpretación diagnóstica confirmado por la inspección, no una demostración de que el audio del juego esté averiado.

Fuentes: `diagnostics/verify_console_controls.py:98`–`:111`; `console_controls.c:108`; `docs/evidence/console_v9_2_20261130/controls_v_resume.json`; EPR original; `research_hw/source_excerpts.md:131` y `:276`–`:284`.

## 5. Qué pruebas existen y qué no prueban

| Evidencia | Resultado que documenta | Límite |
|---|---|---|
| Auditoría nueva, 31 condiciones | Bytes originales, 13 recursos completos, adaptación compilada, fuentes y snapshot coincidentes | No reproduce ni escucha sonido |
| Informes antiguos run04/run05 | Lecturas del driver/bancos y respuestas SNDOFF/SNDON | No prueban salida audible |
| Informe histórico `run28_audio` | 72.102 muestras por canal a 44,1 kHz; 1,635 s; PCM variable; WAV/MOV equivalentes | Otro BIN; no evalúa música, voces o efectos correctos |
| Prueba v9 M posterior a Resume | 248.680 muestras por canal, 5,639 s; 57 ventanas de 100 ms con actividad, según el reanálisis conservado | No es V/W; no prueba todas las pistas o transiciones |
| Informes v9.2 V/W | Sin errores nativos/SMPC en los estados comprobados y controles funcionales | Capturas con `-sound 0`; expresamente no acreditan sonido audible |
| Saturn real con MODE/CD o SAROO | No hay una aceptación física de audio en la evidencia revisada | Pendiente |

El informe de `run28_audio` registra canales izquierdo y derecho idénticos en aquel fragmento. Esto no demuestra separación estéreo, ni se considera por sí solo un defecto: falta una referencia sonora esperada. Que no existan muestras en los raíles PCM16 tampoco descarta recorte en una fase anterior del mezclador.

Los documentos de la sesión WIP de audio del 29 de noviembre mencionan capturas más largas y PCM variable, junto a fallos y reanálisis de límites de la herramienta. Son antecedentes, no una aceptación de los BIN v9.2 actuales. No se han vuelto a abrir ni escuchar las grabaciones originales en esta revisión; los datos históricos se atribuyen a los informes conservados.

El `-sound 0` pertenece al comando del emulador usado para determinadas capturas. **No es una opción de compilación que deje mudos los BIN**. El puente y los recursos de sonido continúan presentes.

Fuentes: `docs/CIERRE_Y_AUDIO.md:80`; `boot_analysis/rtc_guard/audio_capture/run28_audio_independent_review.json`; `docs/SESSION_AUDIO_WIP_20261129.md`; `docs/evidence/console_v9_20261130/release_acceptance.json`; `docs/evidence/console_v9_20261130/independent_review.json:114`; `docs/evidence/console_v9_2_20261130/release_acceptance_v.json` y `_w.json`.

El reanálisis de las medidas de v9 M está en `tecmo-audio-v92/audit/historical_m_audio_pcm.json`; conserva la identidad del WAV `c4b2c323dacc441c7d6961558143a5994178244a5ef3873b62ef33c542c8c68e` y del BIN histórico `1b2beab775605147d1bc5f59034cb6f059aaddcf714a0339cfc5f9ffa6d725e8`. También declara expresamente que no se ha escuchado ni evaluado corrección musical.

## 6. Trabajo necesario antes de afirmar “audio completamente verificado”

1. Comprobar los trece recursos dentro de **cada BIN final** y ligar cualquier ejecución al hash exacto de CD/MODE y de SAROO. La comprobación del directorio de CD por sí sola no verifica el archivo final de distribución.
2. Capturar desde arranque frío con sonido activado: logo, título, selección, VIEW y entrada al partido; comprobar lecturas completas, comandos SMPC, ejecución 68K/SCSP y PCM. No limitarse a reanudar un estado antiguo ya inicializado.
3. Escuchar y contrastar con la referencia arcade eventos identificables: cambios de menú, inicio, acciones del partido, goles, voces/anuncios, final y vuelta al título. Los nombres BIN/SEQ no establecen qué evento contiene cada recurso.
4. Mantener una pausa larga y reanudar, repetir pausa/Resume, volver al título por menú y por combinación, entrar con P2 y completar una transición posterior. Registrar si hay silencio inesperado, repetición, bloqueo, voz cortada o música de la escena anterior. El juego no tiene una orden explícita de pausa 68K/SCSP en el menú actual.
5. Revisar los informes sin usar `sound_task=task12` como evidencia sonora. Una matriz de eventos con grabación y estado 68K/SCSP aporta la prueba que falta; renombrar una etiqueta no la sustituye.
6. Para certificar los dispositivos físicos, ejecutar esas comprobaciones en Saturn con MODE/CD y en SAROO. Un resultado en emulación no certifica salida física.

No se ha identificado en esta revisión un motivo estático para reemplazar el motor de audio, quitar bancos o añadir pistas externas. La respuesta respaldada por la evidencia es: **el audio original está integrado y todos sus recursos están presentes; falta la validación exhaustiva de reproducción y de sus transiciones para llamarlo completamente comprobado**.
