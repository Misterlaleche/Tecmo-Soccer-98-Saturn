# Revisión del partido V (candidato CD/MODE)

BIN `e1d9cde6fbc3a550cdccb54feb522ed22f6ca02f524e22c97fc35fe54a71909d`. El informe `visual_review.json` fija los hashes de vídeo, estado auditado, contacto y fotograma final. No se ha ejecutado emulador durante esta revisión.

El partido Brasil–Corea muestra césped texturado con bandas, línea central y círculo central completos en la presentación y el saque inicial. No se observan zonas negras/vacías que sustituyan el campo en las muestras revisadas. El texto P2 Press Start es amarillo-naranja.

Tras aceptar VIEW, el vídeo conserva un intervalo negro original de 1.935267 a 10.8108 segundos (8.875533 s); no aparece otro loading nativo en los fotogramas revisados. El comienzo de partido contiene el recorrido normal de cámara.

La comparación del distintivo fijo de Brasil en los 73 fotogramas 778–850 da desplazamiento vertical óptimo de 0 píxeles en todos ellos dentro de una búsqueda ±8. No se ve temblor alterno global en esa ventana registrada. Se trata de aproximadamente 1.2 s del marcador ya estabilizado, no de una medición física del sincronismo.

La auditoría nativa de Vmain pasa los controles de código, punteros originales, estado de loading sin uso, TVMD81c3, RBG0 activo, coherencia de sombras/mapas/ciclos y datos no borrados. La revisión separada de bootstrap documenta su primer cuadro y la banda previa. Este resultado no acepta por sí solo el paquete final ni acredita hardware real, otras condiciones de partido o el perfil SAROO W.
