# Tecmo World Cup ’98 → Sega Saturn

## R00 — Auditoría del original y preparación técnica

Fecha: 29 de noviembre de 2026.

**Estado:** investigación del programa original, recuperación de entradas íntegras del ZIP, herramientas verificadas y comparación de vías de conversión. Este paquete no contiene todavía un port ejecutable ni una imagen BIN/CUE del juego.

El objetivo solicitado es llevar Tecmo World Cup ’98 de ST-V a Saturn. La orientación técnica propuesta es conservar su código SH-2 y su utilización de los chips gráficos y de sonido, adaptando las dependencias de la placa arcade. El medio del primer prototipo —SAROO específico o CD/MODE— sigue pendiente de elección.

## 1. Hallazgo que bloquea una construcción completa

La copia disponible de `twcup98.zip` tiene **7.667.401 bytes** y SHA-256:

`a187af597c2a5a294565a84c5f1e3a6e0f212b38305eab6eadc210be408ba939`

Está truncada: falta parte de la última entrada comprimida y no existe el directorio central del ZIP. Se han leído sus registros locales y recuperado exclusivamente las entradas completas que coinciden simultáneamente en tamaño, CRC32 y SHA-1 con el manifiesto de referencia. El archivo de entrada permanece intacto.

| ROM | Tamaño sin comprimir | Resultado real |
| --- | ---: | --- |
| `epr20819.24` | 1.048.576 bytes | Recuperada; tamaño, CRC32 y SHA-1 correctos |
| `mpr20821.12` | 4.194.304 bytes | Recuperada; tamaño, CRC32 y SHA-1 correctos |
| `mpr20822.13` | 4.194.304 bytes | Recuperada; tamaño, CRC32 y SHA-1 correctos |
| `mpr20823.14` | 4.194.304 bytes | Recuperada; tamaño, CRC32 y SHA-1 correctos |
| `mpr20824.15` | 4.194.304 bytes esperados | Incompleta; no validada ni utilizada como ROM completa |

A la última entrada le faltan **45.751 bytes de datos comprimidos**, además de la estructura final del ZIP. Esta cifra no expresa cuántos bytes de ROM sin comprimir faltan. Renombrar el archivo o reconstruir solamente el directorio central no puede recuperar ese contenido.

Para desbloquear la construcción basta con aportar una copia completa de `twcup98.zip` o el chip `mpr20824.15` completo. Identidad del chip pendiente:

- Tamaño: `4194304` bytes.
- CRC32: `4cf18a25`.
- SHA-1: `310961a5f114fea8938a3f514dffd5231e910a5a`.

El conjunto `stvbios.zip` abre correctamente y sus 15 entradas superan la comprobación CRC de ZIP. Incluye las BIOS ST-V japonesa, estadounidense y europea requeridas por las referencias consultadas. La BIOS retail de Saturn adjunta también coincide con la identidad USA/Europa documentada por Mednafen.

## 2. Trabajo que ya se puede aprovechar

Se ha fijado un manifiesto de la revisión **JUET 980410 V1.000**, con hashes de cada chip, transformaciones de bytes, espejos y direcciones del cartucho. Se conserva la procedencia exacta del código de referencia, incluyendo revisión y SHA del archivo.

Se ha comprobado la cadena Linux incluida en el paquete Jo Engine mediante compilación de C, ensamblado SH-2, enlazado y conversión a binario. El resultado de esa prueba es ELF32, big endian, arquitectura SH-2, con entrada `0x06004000`. La dirección de esa prueba se escogió para comprobar herramientas; por sí misma no demuestra el arranque del juego.

Se ha preparado un desensamblador de análisis para SH-2 a partir del código de MAME, manteniendo sus archivos originales y su atribución. Decodifica instrucciones; no ejecuta el juego ni demuestra que una secuencia sea alcanzable. El análisis distingue las instrucciones de sus tablas de constantes y explicita cuándo una dirección RAM depende de una hipótesis de carga.

Los resultados detallados del programa y de los accesos a la protección se conservan en los informes adjuntos. Las ROM recuperadas y las copias de las herramientas grandes no se duplican en este paquete; las herramientas de auditoría permiten reproducir la recuperación con las entradas originales.

El descriptor de carga ya se ha contrastado con la BIOS ST-V USA y con los bytes del juego. Sus direcciones relevantes son:

| Elemento | Evidencia obtenida |
| --- | --- |
| Entrada de la primera etapa de cabecera | `0x06004100` tras cargar la cabecera en `0x06004000` |
| Descriptor principal, offset del programa `0xF20` | Fuente `0x22008000`, destino `0x06004000`, cuenta `0x3E000` longwords, entrada `0x06004000` |
| Copia principal | `0xF8000` bytes: programa `[0x4000, 0xFC000)` → RAM `[0x06004000, 0x060FC000)` |
| Valor inicial de pila comprobado en el programa | `0x060FFB00` |
| Rutina de lectura protegida localizada | `0x06009764` |
| Lectura del flujo protegido dentro del bucle | Instrucción en `0x06009834`, dirección leída `0x24FFFFFC` |
| Llamadas estáticas resueltas | `0x0600512C` para `TECMO.DAT`; `0x060051F4` para selección de `TITLE_W.BIN` / `TITLE_S.BIN` |

Estas son comprobaciones de bytes y desensamblado, no una ejecución del arranque. La continuación `0x06004108` usada por el proyecto de Windows presupone estado residente ya preparado; no debe confundirse con las dos entradas originales anteriores.

## 3. Mapa y protección: datos que condicionan la conversión

El manifiesto declara cinco chips que suman **17 MiB**. Su distribución incluye carriles de bytes y espejos, por lo que abarcan **20 MiB de direcciones desde el inicio del cartucho**, dentro de una ventana ST-V de 48 MiB. La imagen de cartucho no se reconstruye concatenando los archivos sin más. Los detalles exactos están en `research_hw/manifest.json`. [1]

La protección Sega **315-5881**, con clave `05200913`, interviene en el logotipo y en el movimiento de jugadores. La implementación de referencia tiene una condición específica para los límites de secuencia de esta revisión. Hay que verificar las transacciones completas, incluyendo dirección, subclave, longitud y resultado; conocer la clave no demuestra que baste un descifrado lineal de toda la ROM. [1][2]

Propuesta de análisis: identificar las funciones originales que realizan esas transacciones y adaptar sus interfaces con parches comprobados contra los bytes originales. Cada parche deberá fallar de manera explícita si encuentra otra revisión o una firma distinta. Las operaciones de prueba y lectura de registros también cuentan: reemplazar únicamente el flujo de datos descifrados no cubre necesariamente el arranque.

## 4. Dos destinos distintos para el primer prototipo

### Saturn con SAROO compatible

El proyecto `romjapan/saroo-stv` informa de funcionamiento en hardware real para Baku Baku Animal y Karaoke Quiz Intro Don Don!. Ofrece cargador, servicios de BIOS sustituidos, integración de mandos y acceso residente a los datos del cartucho. Requiere hardware compatible con AA24 y una aplicación MCU modificada. **Tecmo World Cup ’98 no está entre sus perfiles compatibles.** [3]

La inspección de sus herramientas encontró nombres, hashes y parches particulares de Baku Baku, además de un constructor específico para Introdon. Por ello, añadir un descriptor con el nombre de Tecmo no basta. Se puede aprovechar la infraestructura, pero habría que desarrollar y comprobar un perfil propio.

**Evaluación:** es la vía propuesta para estudiar un primer prototipo nativo si se acepta SAROO como requisito. Mantener los datos accesibles en sus direcciones originales puede reducir el alcance de la adaptación. Esta evaluación es una inferencia de arquitectura, no una prueba de que Tecmo ya funcione.

No se ha instalado, modificado ni enviado ningún firmware al hardware del usuario.

### Saturn con CD/MODE, con RAM adicional por decidir

En esta vía, el diseño debe resolver qué código y datos permanecen en memoria y qué recursos se cargan en cada transición. Antes de implementar el cargador hay que identificar tanto las lecturas de los SH-2 como las transferencias DMA. Cambiar las direcciones de los datos puede alterar qué transferencias son válidas y qué sincronización necesitan.

Una expansión convencional de 4 MiB puede ampliar los recursos residentes, pero no equivale al mecanismo de residencia del cartucho completo usado por SAROO. Su suficiencia deberá comprobarse con el conjunto de trabajo real de un partido. No se ha decidido que vaya a ser obligatoria ni se ha demostrado que pueda evitarse.

**Evaluación:** ofrece otro alcance de compatibilidad y exige un diseño diferente de carga y referencias a los recursos. La elección del destino cambia trabajo concreto; no es una preferencia cosmética del formato BIN/CUE.

## 5. Papel de Jo Engine y del audio

La cadena de compilación proporcionada es utilizable. El plan propuesto es conservar las rutinas nativas del juego donde sea viable, y emplear las herramientas del SDK para las piezas de integración necesarias. Antes de incorporar un bucle de Jo Engine habrá que comprobar que no compite con las interrupciones, memoria, mandos, vídeo o sonido que ya gestiona el original.

El audio debe investigarse desde el principio: localizar programa de sonido, tablas y muestras, observar su carga y sus órdenes, y mantener la sincronización con la lógica del partido. En este checkpoint no se ha reproducido ni certificado el sonido del juego.

La resolución y la cadencia objetivo deben obtenerse del modo de vídeo y de las actualizaciones del original. No se ha impuesto 320×240, ni se ha atribuido al port una cifra de imágenes por segundo que todavía no se haya medido.

## 6. Referencias adicionales y límites de prueba

La documentación oficial de Mednafen 1.32.1 incluye este título entre los ST-V que fallan por la emulación ausente de descifrado/descompresión. El ejecutable adjunto inicia con controladores SDL sin salida visual y enumera Saturn, pero no se ha comprobado aquí un arranque gráfico de un juego. [4]

MAME también declara la revisión inspeccionada como no funcional y con imperfecciones gráficas y de sonido; registra bloqueos en determinadas situaciones con el portero. La causa sugerida por el comentario es una hipótesis del mantenedor. Hay que contrastar trazas útiles sin convertir el estado de un único emulador en prueba absoluta del comportamiento arcade. [1]

Se ha localizado asimismo `mapacheopi-blip/tecmo-world-cup-recomp-98`, un proyecto experimental para Windows x64. Se han revisado fuentes seleccionadas para orientar el arranque, el mapa y la protección. Su ejecución y sus afirmaciones de jugabilidad no se han validado en esta sesión, y su destino PC no constituye una conversión a Saturn. [5]

## 7. Próximo paso concreto

1. Reponer y validar `mpr20824.15` o el ZIP completo.
2. Elegir el primer destino: SAROO específico o CD/MODE.
3. Completar el mapa de carga y las dependencias del programa recuperado.
4. Preparar el primer cargador que llegue a una pantalla del programa original con registros de diagnóstico reproducibles.
5. Integrar y comprobar protección, controles, vídeo y audio hasta iniciar un partido.
6. Medir en Saturn real las actualizaciones de juego, los tiempos de carga y la sincronización del audio.

Los criterios y el orden de trabajo se amplían en `NEXT_STEPS.md`. El estado jugable de este checkpoint sigue siendo **sin arranque del juego en Saturn**.

## Fuentes

[1] MAME, `stv.cpp`, revisión `dc524e15acfddf13d94455a0c59e7a8ae36ee228`:
https://github.com/mamedev/mame/blob/dc524e15acfddf13d94455a0c59e7a8ae36ee228/src/mame/sega/stv.cpp

[2] MAME, implementación 315-5881 en la misma revisión:
https://github.com/mamedev/mame/blob/dc524e15acfddf13d94455a0c59e7a8ae36ee228/src/mame/sega/315-5881_crypt.cpp

[3] `romjapan/saroo-stv`, revisión `511b601aa40937c49671a27eb7eef3ab28e96ab7`:
https://github.com/romjapan/saroo-stv/tree/511b601aa40937c49671a27eb7eef3ab28e96ab7

[4] Documentación oficial de Mednafen para Saturn/ST-V, válida para 1.32.1:
https://mednafen.github.io/documentation/ss.html

[5] `mapacheopi-blip/tecmo-world-cup-recomp-98`, revisión `317383cfd3efc4e1f094748629948fe392bafbf8`:
https://github.com/mapacheopi-blip/tecmo-world-cup-recomp-98/tree/317383cfd3efc4e1f094748629948fe392bafbf8

Los hashes, tamaños, comprobaciones de herramientas y análisis del binario propio son resultados directos de esta sesión y se documentan en los JSON del paquete. Las hipótesis de conversión se presentan como propuestas, pendientes de ejecución y medición.
