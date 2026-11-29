# Revisión independiente de los archivos de entrega v7

**Resultado: correcta, sin incidencias materiales.** La revisión final pasó 29 comprobaciones de integridad y coherencia. Se leyeron los archivos comprimidos sin extraerlos ni modificar el stage, las capturas o los builds. No hubo nuevas ejecuciones del juego ni compilaciones.

| Archivo | Tamaño | SHA-256 |
| --- | ---: | --- |
| `Tecmo_World_Cup_98_V7_MODE_Carga_Seleccion_20261129.zip` | 9.569.142 bytes | `fe2e9fd72039b16fab65f2e78158970ac8dbc7947f68bf1d93fdcd204c7ae85c` |
| `Tecmo_World_Cup_98_V7_Evidencia_Carga_20261129.tar.xz` | 111.074.560 bytes | `f6affa30a543edcbd0469443e63fc229fa94ecf36e6cc8975665756758e3be8e` |

El ZIP contiene exactamente cuatro archivos ordinarios, con nombres únicos y seguros. Todos se descomprimieron con CRC correcto. `SHA256SUMS.txt` cubre los tres archivos restantes y sus hashes coinciden. BIN y CUE son idénticos byte por byte al build combinado congelado; el CUE apunta al `game.bin` adyacente en modo `MODE1/2352`. Una segunda revisión independiente del ZIP obtuvo las mismas identidades y resultado.

El XZ se abrió después del resultado positivo del empaquetador. Se verificaron el tamaño y SHA-256 de **sus 1.261 miembros**, todos archivos regulares, sin enlaces, rutas inseguras, duplicados ni miembros ajenos al manifiesto. Los **1.260 registros** de `MANIFEST.json` cubren todos los demás archivos, con **283.843.194 bytes** totales descomprimidos al incluir el manifiesto. Se consumió el flujo XZ hasta EOF para validar su cierre de integridad. El SHA-256 del manifiesto es `acc93f024e1b5a32be8965c18c9dbadbe082960a8881b3ce9e609b83331d4922`.

El respaldo mantiene **32 MCA con hashes distintos**. Conserva los BIN, KERNEL y CUE exactos de los tres builds; también incluye los cuatro archivos del suplemento de revisión del stage y la evidencia final de fuentes. Esta comprobación de empaquetado complementa la revisión previa de contenido y linaje, sin sustituirla.

README y CHECKPOINT identifican el commit `c701d38d3a866457bbf5aa0287f2c7a8ec7cdfa2` y el árbol `7884a1b07bf77d90e89a4f31346cae96af26cfa1`. CHECKPOINT enlaza el ZIP exacto por nombre, tamaño y hash. Las instrucciones conservan las dependencias externas declaradas y los límites de la evidencia: tiempos aproximados en Mednafen, muestras FNV observadas por archivo, controles del selector y entrada visible al saque, sin atribuir un cronometraje físico a v7 ni un partido completo.

Detalle verificable: `packaging_review.json`, SHA-256 `89d2b4da123a0a3e4c5d3b3ed5c3af4e709104581f18f071e3135ae813ba2eac`.
