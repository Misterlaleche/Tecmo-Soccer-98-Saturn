# Componentes de terceros

## Desensamblador MAME

Los archivos `research_hw/dasm/sh_dasm.cpp` y `sh_dasm.h` son copias sin modificar del desensamblador SH de MAME en la revisión `dc524e15acfddf13d94455a0c59e7a8ae36ee228`.

Titulares indicados por el código: Juergen Buchmueller y R. Belmont. Licencia BSD-3-Clause. Se mantienen sus encabezados y se incluye el texto de la licencia en ese directorio.

Los archivos `emu.h` y `main.cpp` son adaptadores locales para análisis; no proceden del juego ni reproducen hardware Saturn.

## Referencias del proyecto de Windows

`research_prior/upstream_recomp/` contiene una selección de archivos del proyecto `mapacheopi-blip/tecmo-world-cup-recomp-98`, revisión `317383cfd3efc4e1f094748629948fe392bafbf8`. Su licencia MIT, avisos y los avisos BSD del decodificador 315-5881 se conservan en sus rutas correspondientes.

Esas copias se incluyen como material de desarrollo y comparación. No se han integrado todavía en un ejecutable Saturn. No se incluyen las imágenes de firmware ni las traducciones de código de juego generadas por ese proyecto.

## Metadatos de hardware y ROM

El manifiesto contiene datos de identificación y disposición de chips contrastados con el código MAME fijado en su campo `provenance`. No incluye los bytes de las ROM ni las BIOS.
