# Reducir la espera entre título y selección

## Motivo y alcance

El 29 de noviembre de 2026 el usuario confirma que la entrega v6 arranca y
funciona en su Saturn. Su incidencia pendiente es la espera entre el título y
la selección de equipos. Es una observación del usuario; no incluye modelo,
región, cronometraje ni una prueba física de la siguiente imagen.

El punto de partida es el commit `b41a8fb0fd2452af26d38d7762b091bd742d9044` y
el BIN v6 congelado `fabd1bc77da8c3883618a3815b25e87b80a7ba3e4cbb460dfb060f3df2ed8608`.
No se modifica su evidencia ni se reanudan sus estados con otro kernel.

## Hipótesis comprobable

La transición real desde el título solicita once archivos, 1.509.120 bytes.
El trazado inicial registra 744 sectores de contenido, 40 lotes de contenido
y 32 lecturas unitarias de directorio: 776 sectores y 72 lotes en total.
Los lotes pequeños y las búsquedas repetidas añaden operaciones de CD que
pueden reducirse manteniendo los mismos archivos y controles de integridad.

1. **Baseline:** conservar título visible, aceptación de START, archivos,
   contadores nativos, selector activo y navegación. Las observaciones RAM
   asíncronas acotan eventos; no convierten segundos del host en tiempo de
   Saturn. El antiguo `boot60` ya cargaba una demostración y no es este
   denominador.
2. **Primer cambio aislado:** elevar el máximo de lectura de 32 a 96 sectores
   y vaciar los datos de todas las particiones con `0x4804` antes de cada
   lectura. El controlador tiene propiedad exclusiva; se conservan filtros,
   conexiones, esperas, recuento exacto y errores. Comprobar capacidad,
   límites, contenido y recuperación de espacio en pruebas de host, compilar,
   congelar y medir desde un arranque nuevo.
3. **Segundo cambio aislado:** si pasa la revisión, sustituir la pista global
   del directorio por ocho pistas de un byte elegidas por los dos primeros
   caracteres. Una colisión solo altera el inicio del recorrido acotado.
   Repetir pruebas de nombres, errores, colisiones, reinicio y directorios
   grandes; medir su contribución después del primer cambio.
4. **Aceptación:** exigir el mismo contenido y secuencia de carga, menos
   operaciones y una reducción temporal observada, sin error terminal ni
   cambio de fronteras. Verificar selección, confirmación y una continuación
   breve de juego. No atribuir a la prueba un partido completo ni tiempos
   físicos que no se han medido.
5. **Entrega:** conservar disco/payloads/mapa/estados exactos, publicar código
   y evidencia compacta en Git, actualizar recuperación y manifiesto y
   entregar BIN/CUE más respaldo incremental verificable.

## Límites conservados

Reserva residente `0x06000d00..0x06003d00`; ventana privada
`0x06003d00..0x06004000`. BIOS, programa original, política de entradas y
diagnóstico de arranque mantienen sus contratos. Se utiliza la instalación
ya preparada de Jo Engine 2026.7; los dos adjuntos del SDK que no llegaron a
estar disponibles no se utilizan como nuevas entradas.
