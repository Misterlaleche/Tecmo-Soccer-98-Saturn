# Tecmo World Cup '98 — Saturn MODE/CD — R01

**Primer disco de diagnóstico nativo, probado en Mednafen. El juego completo todavía no arranca.**

## Empezar

- Disco compilado: `disc/game.cue` y `disc/game.bin`, juntos en la misma carpeta.
- Guía completa, límites y reproducción: [native_probe/README.md](native_probe/README.md).
- Captura real: [evidence/positive/frame.png](evidence/positive/frame.png); vídeo: `evidence/positive/capture.mp4`.
- Verificación de memoria: `evidence/positive/verified_execution.json`.
- Validación de sectores, archivos y RAM: `evidence/disc_validation.json`.
- Rechazo de un archivo alterado sin ejecutar instrucciones originales: `evidence/negative/verification.json`.
- Catálogo y contrato del lector: [cd_analysis/README.md](cd_analysis/README.md).

## Resultado

Dos pasadas automáticas leen los archivos del CD y completan diez llamadas a rutinas SH-2 originales. La matriz, los cuatro casos de flags, el contexto GBR/SP/SR y las zonas de protección de memoria pasan. La captura y una lectura independiente de RAM confirman el resultado. La prueba funciona sin expansión de RAM en el emulador. No se ha probado en Saturn/MODE físico.

## Entrada que sigue faltando

`mpr20824.15`, 4.194.304 bytes, CRC32 `4cf18a25`, SHA-1 `310961a5f114fea8938a3f514dffd5231e910a5a`. El ZIP actual sigue truncado. El catálogo tiene 198 recursos completos en chips verificados, uno parcial, 35 ausentes y un registro final sin tamaño. Los bytes protegidos todavía necesitan validar el descifrado.

## Contenido y procedencia

El paquete conserva el código nuevo, herramientas y análisis anteriores necesarios, ELF/mapa, disco y evidencias. No incluye las ROM completas, las BIOS ni el SDK/emulador completos. El disco sí contiene los 182 bytes de fragmentos originales transformados desde el programa aportado, además del cargador compilado con Jo Engine. Su aviso MIT está en `third_party/JoEngine_LICENSE.txt`; las fuentes de referencia conservan sus avisos junto a ellas.

`SHA256SUMS.txt` permite comprobar los archivos del paquete. `STATUS.json` recoge el estado técnico.
