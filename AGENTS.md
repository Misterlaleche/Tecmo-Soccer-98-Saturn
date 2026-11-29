# Continuidad del port

El objetivo es Tecmo World Cup '98 de ST-V en Sega Saturn, con CD/MODE. Empieza leyendo `docs/ESTADO.md`, `docs/RECUPERAR.md` y `docs/ARQUITECTURA.md`. Los README históricos describen estados anteriores; conserva esa historia.

Trabaja desde los chips World Cup verificados. No mezcles `epr20820` de World Soccer con `epr20819.24`. Mantén los hashes, los límites de memoria, las convenciones ABI y los checks de bytes previos de cada parche.

El kernel residente está limitado a `0x06000d00..0x06003d00`; la ventana privada ST-V termina en `0x06004000`. Cualquier cambio de esas fronteras necesita una justificación técnica y validación del mapa completo. Los servicios desconocidos deben producir una parada registrada; no devolver éxito ficticio.

Conserva cada configuración de disco, kernel, manifiesto y estado antes de recompilar. Verifica el estado contra el mismo build que se ejecutó. Distingue pruebas de host, compilación SH-2, ejecución de emulador y pruebas de Saturn físico. No llames jugable al port hasta verificar un partido.

Las ROM, BIOS, recursos y discos completos son entradas/salidas locales excluidas por `.gitignore`. Versiona el código, los contratos, las recetas y los informes compactos. Actualiza `docs/ESTADO.md` con el siguiente punto real de ejecución y regenera `docs/source_manifest.json` después de cambios de fuentes; no cambies los hashes históricos para que coincidan con un build nuevo.
