# Revisión del partido W (candidato SAROO, emulación)

BIN `f7122de00b200061e7125c4063dde86909891e9795e8fe8e2ac4ade1aabc2f2b`. El informe `visual_review.json` fija los hashes de vídeo, auditoría nativa, contacto, secuencia consecutiva y fotograma final. No se ha ejecutado emulador durante esta revisión.

El partido Brasil–Corea muestra césped texturado con bandas, línea central y círculo central completos en la presentación y el saque inicial. No se observan zonas negras/vacías que sustituyan el campo en las muestras revisadas. El texto P2 Press Start es amarillo-naranja.

Tras aceptar VIEW, el vídeo conserva un intervalo negro original de 1.95195 a 10.86085 segundos (8.9089 s); no aparece otro loading nativo en los fotogramas revisados. El comienzo de partido contiene el recorrido normal de cámara.

La ventana de alineación se eligió a partir del contacto propio W: el marcador está asentado en 810, y se inspeccionaron además los fotogramas consecutivos 810–817. La comparación del distintivo fijo de Brasil en los 67 fotogramas 810–876 da desplazamiento vertical óptimo de 0 píxeles en todos ellos dentro de una búsqueda ±8. No se ve temblor alterno global en esa ventana registrada. Es aproximadamente 1.1 s del marcador estabilizado, no una medición física del sincronismo. No se reutilizó el índice inicial 778 de V.

La auditoría nativa de Wmain pasa sus propios controles de identidad, código, punteros originales, estado de loading sin uso, TVMD81c3, RBG0 activo, coherencia de sombras/mapas/ciclos y datos no borrados. Esta revisión no acepta por sí sola el paquete final ni acredita hardware SAROO real u otras condiciones de partido.
