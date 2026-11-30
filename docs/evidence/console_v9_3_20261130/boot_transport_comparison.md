# Arranque AA recuperado frente a AC con JOLZ

JOLZ reduce el LOADING inicial en **84 fotogramas / 1,4014 segundos (30,66%)** en estas dos capturas exactas. El negro nativo posterior conserva **337 fotogramas / 5,622283 segundos**. No se atribuye a ese negro el ahorro del bootstrap.

| Intervalo observado | AA recuperado | AC JOLZ | Diferencia |
| --- | --- | --- | --- |
| Primer LOADING completo | fotograma 707, 11,828483s | fotograma 707, 11,828483s | 0 |
| LOADING, inclusivo | 707–980; 274 frames | 707–896; 190 frames | −84 frames |
| Duración visible del LOADING | 4,571234s | 3,169834s | −1,4014s |
| Negro posterior, casi negro | 981–1317; 5,622283s | 897–1233; 5,622283s | 0 |
| Primera imagen del fundido TECMO | fotograma 1318, 22,022s | fotograma 1234, 20,6206s | 1,4014s antes |

## Identidad y alcance

- AA BIN: `b5ad847acd27dca969d92ae3ea9037964ab66cc5b0743f520fc3241b5ed03b22`.
- AC BIN: `a43956e067f1fd1b1a422083234d359f1f9c13967dc4586b8d44dc6d3a3f426e`.
- Ambos usan la misma BIOS, cartucho desactivado, arranque frío y sonido desactivado. Los recibos, los discos, los vídeos y los MCA conservan sus hashes reales y las entradas no cambiaron durante la ejecución.
- KERNEL, PROGRAM, TRANSFER y runtime son exactamente iguales entre candidatos. PROGRAM SHA-256: `90d8cc6bac3326c540e31f47044264825364ecbb171013c2b17c637f73911267`. KERNEL: `c709161c68e3ff605fb25f7c0edd37cd6e29543a1db64c4ddd719b61f9b166f8`.
- `BOOTPG.BIN` de AC mide405.404 bytes. Su descompresión mediante el codec JOLZ suministrado por el SDK reproduce exactamente PROGRAM de 1.015.808 bytes. Los manifiestos y los discos completos difieren por diseño.

## Inspección visual

La hoja `boundaries_compact.png` empareja primer y último LOADING, retirada, último negro, primer fundido y logo iluminado. El primer LOADING de ambos está completo; el diseño y la colocación coinciden y la barra pasa de vacía a llena. Sólo aparece ese diseño inicial. Los fotogramas 0–706 son idénticos en píxeles y PTS. Los 337 fotogramas del negro posterior también son idénticos al desplazar AC 84 frames. Los primeros fotogramas del fundido TECMO son idénticos; las muestras posteriores muestran la misma geometría, sin afirmar igualdad binaria de todos los fotogramas H.264.

La franja blanca previa al LOADING permanece en el fotograma 686 (11,478133 s), idéntica en ambas capturas. No se asigna una causa de hardware a esa observación. El intervalo casi negro admite como máximo25 píxeles con algún canal RGB>12; contiene dos fotogramas con unos pocos píxeles distintos del negro estricto. Su duración no equivale por sí sola a tiempo de transporte CD.

Las duraciones proceden de los PTS de los límites, con final excluido. No se usa la tasa media de todo el vídeo, afectada por cambios de modo durante la BIOS. Las capturas originales permanecen intactas en `/tmp/tecmo-v93-runs`; `identity.json` y `boot_comparison.json` fijan sus huellas y método. La evidencia es de software; no certifica señal física ni rendimiento en MODE/SAROO.
