# Empaquetador compacto v9.3

Archivo preparado: `package_final_v93.py`. Puede copiarse sin cambios a
`tools/package_console_v93_compact.py`: cuando está dentro del repositorio,
detecta ese repositorio automáticamente. También admite `--repo`.

## Construcción de los dos ZIP

```bash
python3 tools/package_console_v93_compact.py \
  --source-ref COMMIT_FINAL \
  --evidence docs/evidence/console_v9_3_20261130 \
  --output /ruta/nueva/entrega_v93
```

`--output` debe ser un directorio que todavía no exista. No se reemplaza una
entrega anterior. Los freezes predeterminados son:

- `/tmp/tecmo-v93-runs/build_ae_reuse`, perfil CD/MODE.
- `/tmp/tecmo-v93-runs/build_af_reuse`, perfil SAROO.

`--freeze-root` permite recuperar ambos freezes en otra ubicación. Los BIN
quedan fijados a los SHA-256 reales de AE y AF; cambiar simplemente el nombre
de una carpeta no permite sustituir la imagen validada.

El directorio `--evidence` debe contener los archivos reales:

- `release_acceptance_ae.json` y `release_acceptance_af.json`.
- Los informes de identidad referenciados por esas aceptaciones, con rutas
  relativas a ese mismo directorio y sus hashes correctos.
- `LEEME_CD_MODE.md` y `LEEME_SAROO.md`. Se pueden indicar otras rutas mediante
  `--readme-cd-mode` y `--readme-saroo`.

El wrapper crea un índice temporal de los informes UTF-8 existentes dentro
de `--evidence`; no crea ni completa una aceptación. No incorpora binarios,
capturas, vídeos ni archivos originales a ese índice.

## Validación y contenido

El empaquetador original `tools/package_console_release.py` se ejecuta
**íntegro y sin modificar** para cada perfil dentro de un directorio temporal.
Así siguen vigentes sus comprobaciones de aceptación explícita, identidad,
inventario congelado, todas las fuentes consumidas frente al commit Git y la
excepción verificada de `payload_generated.h`. También se exige que el
verificador original coincida con su contenido en el commit seleccionado.

El wrapper comprueba adicionalmente los perfiles CD_MODE/SAROO, los hashes
actuales de BIN/ISO/CUE/IP contra `disc_verification.json`, la igualdad directa
entre los datos de usuario de todos los sectores BIN y el ISO, el área de
arranque y el CUE de una pista MODE1/2352. La verificación EDC/ECC se conserva
del informe congelado aprobado y se liga a los hashes exactos de las imágenes;
no se presenta como un nuevo cálculo de ECC.

Los dos ZIP finales son:

- `TecmoWorldCup98_v9.3_CD_MODE.zip`
- `TecmoWorldCup98_v9.3_SAROO.zip`

Cada uno contiene únicamente su carpeta `CD_MODE` o `SAROO` con
`TecmoWorldCup98.bin` y `TecmoWorldCup98.cue`, más `LEEME.md`, `SHA256SUMS`,
`MANIFEST.json` y tres informes JSON compactos de aceptación, identidad y
empaquetado. El nombre FILE del CUE se verifica tras el cambio de nombre.
No se duplica el freeze, el árbol Git, el SDK ni las ROM/BIOS fuente en el ZIP
final. Los paquetes completos temporales se eliminan después de la validación.

Antes de entregar, se comprueban CRC, tamaño y SHA-256 de **todos** los miembros
de cada ZIP. Los dos perfiles deben terminar correctamente antes de crear
la carpeta final. Allí se añaden `package_artifacts.json` y un `SHA256SUMS`
para los dos archivos ZIP.

## Pruebas sin entregar archivos

```bash
# Sólo fuentes/freeze/disco; no evalúa aceptación ni produce un ZIP.
python3 tools/package_console_v93_compact.py \
  --source-ref COMMIT_FINAL --evidence RUTA_E --output RUTA_NUEVA \
  --check-sources-only

# Ejecuta empaquetado y comprobación completos en temporales, sin entrega final.
python3 tools/package_console_v93_compact.py \
  --source-ref COMMIT_FINAL --evidence RUTA_E --output RUTA_NUEVA \
  --validate-only
```

Comprobado contra las fuentes reales del commit
`988662b9016008d1e7720caaa077fec1176bdf85`: **194 archivos congelados y 109
fuentes no generadas coincidentes por perfil**, más una cabecera generada
validada contra su payload. BIN/ISO/CUE/IP también pasan. La primera llamada
completa rechazó correctamente la ausencia del README, sin crear entrega.
Un control negativo con el commit antiguo `d7745445690485cbc7a15ec4681be577da34ec73`
también se rechazó porque `build_original.py` no coincide con lo compilado.

Después de recibir los dos README finales se ejecutó **`--validate-only`
íntegro con las aceptaciones reales**: ambos perfiles aprobaron el empaquetador
original, la extracción compacta y el CRC/SHA-256 de los ocho miembros del ZIP.
Los ZIP temporales medían **10.068.023 bytes (CD_MODE)** y **10.066.593 bytes
(SAROO)**, con el mismo CUE renombrado coherente y los BIN fijados de AE/AF.
La aceptación identifica 27 estados para AE y 20 para AF. No se creó carpeta
de entrega y todos los ZIP temporales se eliminaron automáticamente de `/tmp`.
Estos tamaños son los de esa prueba: el commit final, fechas del ZIP y recibos
pueden cambiar el tamaño/hash del contenedor sin cambiar el BIN validado.

La ejecución final debe usar el commit definitivo después de incorporar
documentación y esta herramienta. Repetirá por sí misma todas las puertas
de verificación antes de escribir los entregables.

El script no ejecuta emulación, compilación, operaciones de red ni push.
La comprobación de Git se refiere a un commit local; no presupone publicación
en GitHub. La aceptación física sigue marcada como no probada.
