# Revisión visual del arranque W — SAROO, v9.2

## Identidad y alcance

Revisión de la grabación existente `w_cold35/capture.mp4`, sin ejecutar el emulador ni modificar producción. BIN W SHA-256: `f7122de00b200061e7125c4063dde86909891e9795e8fe8e2ac4ade1aabc2f2b`. MP4 SHA-256: `9ad3119c8dd2730b86a07aee267e338dcd9c93e20b189e21af9e3db7688eb1b8`. Se decodificaron 2.051 fotogramas; la entrada de vídeo y las imágenes del disco permanecen intactas según sus recibos y comprobaciones.

La inspección visual cubre 11–24 segundos mediante [hoja general](contact.png), [límites exactos](boundaries/contact.png) y [primer LOADING a tamaño completo](boundaries/selected_07.png). Los números de fotograma empiezan en cero; tiempos del MP4, no mediciones de Saturn física.

## Observaciones

| Momento | Resultado observado |
| --- | --- |
| 686; 11,478133 s | Franja blanca vertical derecha durante un fotograma, antes del loader. En 640×480 ocupa x=582..639, y=16..463: 25.984 píxeles. El RGB decodificado coincide con el mismo fotograma de V. |
| 704–706 | Negro; no se publica el fondo parcialmente dibujado que aparecía en el intermedio T2. |
| 707; 11,828483 s | Primer LOADING visible completo: fondo azul oscuro, título, letras amarillo-naranja, contorno íntegro de barra vacía, PLEASE WAIT y adornos. |
| 707–992 | El mismo diseño permanece mientras la barra avanza hasta llenarse. No se observa un segundo diseño. |
| 993–1369; 16,599917→22,889533 s | Intervalo casi negro de 377 fotogramas, 6,289616 s. Hay 375 fotogramas estrictamente negros; 1063 y 1064 contienen un único píxel iluminado cada uno. No aparece otra pantalla de carga. |
| 1370; 22,889533 s | Primer contorno tenue de Tecmo; después entra el logo con su fundido. |

La franja de 686 dura aproximadamente 16,684 ms en esta grabación. Su fase es anterior a la primera imagen del loader; no hay traza de ejecución que demuestre su causa. No se atribuye al reloj, al SDK ni a una pérdida física de sincronía.

## Comparación visible con V

V y W muestran el mismo diseño completo desde su primera imagen, la misma franja previa y la misma secuencia de retirada antes de Tecmo en estas capturas. Esto compara imágenes grabadas en software. No permite concluir que CD/MODE y SAROO tengan el mismo tiempo de carga en hardware.

## Resultado y límites

Se cumple el criterio visual acotado: primer LOADING completo y único antes de Tecmo; no se ha observado el segundo loader de N. La franja blanca anterior sigue presente como limitación explícita. El intervalo negro posterior se conserva conforme a la política de no añadir loaders después del bootstrap.

Esta revisión no inspecciona césped, juego, pausa, entrada P2 ni BIOS; sus informes son independientes. El framebuffer de Mednafen no mide la señal eléctrica de una Saturn y no certifica la eliminación del temblor comunicado en MODE físico. Los datos y hashes de fotogramas están en [observations.json](observations.json).
