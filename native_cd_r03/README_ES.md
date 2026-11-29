# Tecmo World Cup ’98 — trabajo nativo para Saturn MODE/CD (R03)

## Estado comprobado

**Hay un CD de Saturn ejecutable que muestra el logotipo y el título originales y ejecuta sus importadores SH-2. Todavía no es el juego completo ni permite jugar un partido.**

Se usa la ROM World Cup completa verificada en R02 y el Jo Engine proporcionado. El SDK está presente: 166.457.630 bytes, SHA-256 `f3e6de2bb77660daa87d77068de1f6335a96b367373b8c76a302d1b371b46532`. La falta de archivos ya no bloquea este trabajo.

## Imagen principal

Abrir `native_cd_r03/runtime/game.cue`, manteniendo `game.bin` a su lado. El disco arranca, carga el logotipo y después el título World Cup. A vuelve a cargar el otro recurso, B muestra información y START solicita el reproductor de CD de Saturn. El código de estas entradas está integrado; la ejecución automática de logotipo/título es la prueba observada.

La imagen se ha probado en Mednafen 1.32.1 como **Saturn con BIOS comercial y sin cartucho de expansión**. No se ha probado en una Saturn física ni en un MODE real. El audio estaba desactivado; no se afirma funcionamiento del sonido.

La captura real está en `native_cd_r03/runtime/evidence/run02/capture.mp4`; la imagen final en `frame.png`. No son imágenes de referencia ni recreaciones del título.

## Qué está implementado y medido

- Descifrado y descompresión de `TECMO.DAT`, `TITLE_W.BIN` y `TITLE_S.BIN`, con hashes de los cuatro bancos de datos, límites de lectura y estructura de paleta/texturas comprobados. La versión principal mantiene World Cup; no mezcla el programa World Soccer.
- Exportación de los 234 recursos con límites conocidos del directorio. Tres se sustituyen por la salida descifrada demostrada; los otros 231 conservan sus bytes en orden de CPU. Su mera exportación no demuestra todos sus usos durante el juego. `DUMMY.DAT` no tiene longitud establecida y no se inventa una.
- Lectura de CD y ejecución de las rutinas originales de importación de paletas y texturas, reubicadas mediante sustituciones concretas de sus literales de dependencias.
- Cuatro llamadas originales completadas, siete copias y 372.864 bytes copiados por peticiones de esos importadores. Se leyeron 373.448 bytes lógicos de archivos, incluidos los dos fragmentos de código.
- Comparación independiente de los **315.392 bytes de las cuatro texturas del título** con la VRAM real del estado emulado, y de los **512 bytes de paleta** con CRAM. Todos coinciden. También coinciden el código ejecutado, salvo los literales previstos, y las filas de texturas reconstruidas por la rutina original.
- Lector de CD autónomo: controla los registros del bloque CD, interpreta el directorio ISO9660 y utiliza un búfer propio de 2 KB. En `direct_cd_probe`, localizó y volvió a leer los **315.936 bytes completos de `TITLE_W.BIN`** sin llamadas al sistema de archivos de Jo después de tomar el control. Una lectura independiente de RAM verifica todos los bytes.
- Arranque original instrumentado: `boot_analysis/probe` transfiere el programa a su dirección original y ejecuta la entrada `0x06004000`. La prueba comprobó los borrados originales de memoria y se detuvo deliberadamente al llegar a la primera llamada de servicio ST-V, `0x06000628`. Sus 19 comprobaciones finales pasan. Eso establece un límite de ejecución, no un arranque completo.

## Qué falta para un port jugable

La BIOS de ST-V mantiene servicios y datos que no coinciden con la BIOS de Saturn. Instalar sus punteros directamente sobrescribiría código de la BIOS comercial. El lanzador `original_boot` ya reubica sus literales, enlaza los lectores y ejecuta correctamente el reinicio adaptado. Queda integrar los mandos, créditos y memoria arcade, ejecutar el bucle original, el audio, la selección de equipos y el partido, y comprobar los tiempos en hardware.

El título de R03 utiliza el bucle de presentación de la conversión. No se presenta como si fuera el menú o el partido original. La investigación y los componentes de arranque se conservan con sus límites explícitos.

## Arranque original completo añadido al checkpoint

`original_boot` coloca los 992 KiB completos del programa en su ubicación original y distribuye los 234 recursos en el CD. El kernel independiente ocupa una reserva inferior a la entrada del juego, mantiene la BIOS retail y registra cualquier servicio ST-V todavía pendiente.

La ejecución `evidence/run01` llegó al servicio 628 con la copia de programa y BIOS comprobadas; sus 14 comprobaciones independientes pasan. La ejecución `evidence/run02` incorporó el reinicio derivado de la BIOS ST-V: se ejecutó una vez sin error, continuó hacia SGL y completó la inicialización del CD. Se detuvo deliberadamente en el servicio 610, llamado desde `0605e780`. Sus 15 comprobaciones independientes pasan. Las imágenes exactas están en `snapshots/default628` y `snapshots/reset_only`.

La imagen de trabajo también incorpora adaptadores para dos tablas leídas directamente del cartucho y para las dos operaciones originales de reset del sonido. Esas rutas solo se han compilado hasta este checkpoint; no se afirma su ejecución. El código de entradas y créditos y el muestreador de mandos estaban en integración. Los informes junto a cada componente distinguen las pruebas de lógica en el equipo de desarrollo y las ejecuciones reales del SH-2 emulado.

Este checkpoint ya incluye las fuentes y las dos imágenes de arranque que habían quedado fuera de la primera entrega antes de la desconexión del entorno. El ejecutable gráfico de `runtime` sigue siendo la demostración visual comprobada; `original_boot` es el lanzador experimental para avanzar hacia el juego completo.

## Reproducción

El paquete contiene código, herramientas, recursos derivados de los archivos aportados e imágenes de CD. No incluye BIOS, SDK completo ni emulador. Se necesitan Python 3 y un compilador C++ para regenerar recursos; para compilar el ejecutable se necesita el SDK suministrado. Las herramientas de ISO incluyen la dependencia PyCdlib.

Desde la raíz del paquete, con las rutas de tus archivos:

```sh
python3 cd_environment/setup_sdk.py --archive /ruta/joengine-2026.7.zip --appimage /ruta/Mednafen.AppImage
python3 cd_environment/build_project.py native_cd_r03/runtime
python3 native_cd_r03/tools/verify_disc.py native_cd_r03/runtime --output verificacion_cd.json
python3 cd_environment/run_headless.py native_cd_r03/runtime/game.cue --bios /ruta/mpr-17933.bin --out-dir prueba_nueva --seconds 30
```

La grabación sin pérdida temporal puede ocupar varios cientos de MB antes de convertirse a MP4. Para comprobar solamente el estado de ejecución, `native_cd_r03/tools/run_state.py` evita esa grabación. Ambos requieren una carpeta de salida nueva.

Los detalles de los contratos, direcciones, formatos y licencias están junto a cada componente. Los verificadores aceptan rutas a los archivos `.mca` producidos por la ejecución. Los estados completos se mantienen fuera del paquete; los informes y sus hashes vinculan las comprobaciones a la ejecución observada.

## Incidencias conservadas

La primera captura del título quedó invalidada por falta de espacio temporal. La segunda concluyó correctamente sin cambiar el código. La primera prueba del arranque expuso el cambio automático de bancos del framebuffer: se detenía el dibujo, pero seguía cambiando el banco visible para la CPU. La toma de control se corrigió sincronizando el modo manual; la segunda ejecución pasó las 19 comprobaciones. Los informes fallidos se conservan para no ocultar esa evolución.
