# Tecmo World Cup '98: revisión de los archivos y del truncamiento

Fecha: 29 de noviembre de 2026. Objetivo del proyecto: Saturn con MODE/CD.

## Resultado principal

Las nuevas copias `twcup98 2.zip` y `twcup98 4.zip` son completas y exactamente iguales. Los cinco chips del juego pasan tamaño, CRC32 y SHA-1 contra el manifiesto de MAME. Ya está disponible y verificado `mpr20824.15`: 4.194.304 bytes, CRC32 `4cf18a25`, SHA-1 `310961a5f114fea8938a3f514dffd5231e910a5a`.

El conjunto contiene 17.825.792 bytes de ROM: un programa de 1 MiB y cuatro bancos de datos de 4 MiB. Se adopta `twcup98 2.zip` como entrada actual del proyecto. La otra copia nueva puede servir de referencia idéntica. Los originales permanecen intactos.

## Qué significa «truncado» en este caso

La copia antigua es exactamente el principio de las nuevas, cortado antes de llegar al final:

| Copia | Tamaño exacto |
|---|---:|
| `twcup98.zip`, antigua | 7.667.401 bytes |
| `twcup98 2.zip`, completa | 7.713.481 bytes |
| Diferencia | 46.080 bytes, exactamente 45 KiB |

La cola ausente se compone de 45.751 bytes del flujo comprimido del último chip, 285 bytes de directorio central, 22 bytes del registro de cierre y 22 bytes de comentario. No es simplemente un ZIP con otro nivel de compresión: la copia corta conserva exactamente los mismos bytes anteriores al corte.

La especificación de PKWARE exige el registro de fin del directorio central y la correspondencia entre las cabeceras de los archivos y su directorio. Que podamos recuperar entradas anteriores no convierte el contenedor corto en un ZIP completo. Véase [APPNOTE, secciones 4.3.1–4.3.2 y 4.3.16](https://pkware.cachefly.net/webdocs/casestudies/APPNOTE.TXT).

## Qué pudo causarlo y qué no puede saberse

La evidencia demuestra la pérdida de una cola de bytes. No permite identificar qué operación la provocó: la descarga original, una copia, una subida, el almacenamiento o la entrega posterior del adjunto. Una transferencia incompleta o una escritura interrumpida son explicaciones compatibles, pero no están demostradas como causa concreta.

La documentación de [libcurl](https://curl.se/libcurl/c/libcurl-errors.html) distingue las transferencias de tamaño incorrecto, los errores de escritura y los tiempos agotados. La guía de [recuperación de 7-Zip](https://www.7-zip.org/recover.html) distingue fallos de datos y ausencia de cabeceras finales; se refiere al formato 7z y no identifica la causa de nuestro ZIP. Ninguna de estas referencias puede atribuir el problema de este archivo a un dispositivo o servicio concreto sin registros adicionales.

El manifiesto primario de MAME declara los cinco chips completos y sus hashes. No marca sus declaraciones como BAD_DUMP o NO_DUMP ni define un archivo ZIP recortado como requisito. Una limitación de emulación o la protección del juego es un problema distinto de la integridad del archivo de transporte.

## Corrección importante del informe R01

En R01 se aceptaron únicamente chips completos que pasaban su verificación. Como el último chip no podía completarse, sus recursos se clasificaron como ausentes de la cobertura verificada. Decir que todos esos bytes estaban físicamente ausentes del ZIP fue demasiado categórico.

La comparación con la nueva copia permite comprobarlo ahora:

- La descompresión parcial del último chip antiguo produce 3.080.772 bytes.
- Todos esos bytes coinciden exactamente con el prefijo del chip completo nuevo.
- Ese prefijo ya llega más allá del final de los 234 recursos delimitados por el catálogo, incluido `FBI.DAT`.
- La parte no recuperada empieza en el offset `0x2f0244` del chip, equivalente a `0x00ef0244` del sistema de archivos.
- El último recurso delimitado termina antes, en `0x00e520c8`.

Por tanto, los recursos estaban en la parte recuperable, aunque no se habían admitido como parte de un chip íntegro verificado. La nueva copia resuelve la verificación completa y evita tener que basar el trabajo en una recuperación parcial.

La cola no recuperada equivale a 1.113.532 bytes descomprimidos: 64.956 bytes de contenido mixto y un último bloque de 1.048.576 bytes formado íntegramente por `FF`. El contenido mixto queda fuera de los intervalos delimitados por el catálogo, pero eso no demuestra que ninguna rutina pueda consultarlo mediante accesos directos. Los límites exactos, hashes y comprobaciones están en `forensics/forensic_report.json` y `root_crosscheck.json`.

## ¿Puede ser beneficioso recortar?

Eliminar relleno o duplicados conocidos de una distribución preparada puede ahorrar espacio, siempre que se preserve el comportamiento y el mapa de direcciones que necesita el programa. La presencia de un bloque uniforme de `FF` puede servir para estudiar esa posibilidad.

Cortar el final del ZIP deja un flujo incompleto y elimina sus estructuras de cierre. Ese recorte no es una optimización utilizable del port. La compresión sin pérdida sí permite disminuir el tamaño de transporte y recuperar después todos los bytes originales. El formato [7z](https://www.7-zip.org/7z.html) admite LZMA y compresión sólida, usados en los archivos nuevos de World Soccer.

Tampoco se obtiene automáticamente más velocidad en Saturn porque el ZIP de entrada sea menor. El rendimiento dependerá del código ejecutado, los recursos que se carguen y cómo se organicen las transferencias y la memoria en la versión de CD.

## Todos los archivos nuevos revisados

| Archivo aportado | Bytes | Resultado |
|---|---:|---|
| `twcup98 2.zip` | 7.713.481 | ZIP completo; cinco chips World Cup verificados |
| `twcup98 4.zip` | 7.713.481 | Idéntico al anterior, byte por byte |
| `twsoc98.zip` | 289.936 | ZIP válido; únicamente el programa de la variante World Soccer |
| `twsoc98.7z` | 5.516.227 | 7z íntegro, LZMA sólido; 20 miembros y 25.231.360 bytes descomprimidos |
| `twsoc98 2.7z` | 5.516.227 | Idéntico al anterior, byte por byte |

Los 7z contienen los cinco chips World Soccer, catorce ROMs de 512 KiB y `epr-18022.ic2` de 64 KiB. Todos sus miembros pasan las comprobaciones de tamaño y CRC almacenadas; los cinco del juego también pasan los SHA-1 esperados. Los cuatro bancos MPR son los mismos de World Cup. El programa es distinto: `epr-20820.ic24` pertenece a World Soccer; se mantiene separado de `epr20819.24`, usado por este port de World Cup.

El pequeño `twsoc98.zip` es coherente con un conjunto MAME dividido: guarda el programa distinto de la variante y depende del conjunto principal para los bancos comunes. La [documentación oficial de MAME sobre conjuntos](https://docs.mamedev.org/usingmame/aboutromsets.html) explica este mecanismo. No significa truncamiento del ZIP.

## Estado del proyecto después de la revisión

El catálogo conserva sus 235 registros: 234 recursos con límite conocido y el último `DUMMY.DAT`, cuyo tamaño no se deduce del catálogo porque no tiene un registro siguiente. Ahora los 234 recursos tienen cobertura completa procedente de chips verificados. Los hashes de los 198 recursos ya aceptados en R01 no cambian.

La falta de una copia íntegra del último chip deja de ser un bloqueo. Siguen pendientes el descifrado validado de los recursos protegidos, el lector de CD integrado en el juego, los servicios necesarios de ST-V y el arranque completo. Esta revisión no modifica el código de R01, no crea una nueva imagen de juego ni añade una nueva prueba de ejecución.

El adjunto `joengine-2026.7(1).zip` fue señalado como no disponible en esta nueva tanda. No se ha usado esa nueva entrega del SDK en la revisión. Las comprobaciones anteriores del entorno pertenecen al turno anterior.

## Fuentes y reproducción

Fuente primaria del manifiesto: [MAME, stv.cpp](https://github.com/mamedev/mame/blob/dc524e15acfddf13d94455a0c59e7a8ae36ee228/src/mame/sega/stv.cpp), commit `dc524e15acfddf13d94455a0c59e7a8ae36ee228`, blob `f0995a90e64139c93c03cde1e135cccd91730463`, declaraciones de World Cup y World Soccer. Se obtuvo mediante el conector de GitHub; la apertura web directa del mismo archivo no estuvo disponible. Su procedencia resumida está en `mame_variant_provenance.json`.

`README.md`, `forensics/README.md` y `sevenzip/README.md` contienen los comandos y requisitos. Los scripts leen las entradas aportadas y producen metadatos de auditoría. El paquete de esta revisión contiene informes, hashes y herramientas; no duplica las ROM completas ni el SDK.
