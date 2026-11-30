# Cargas de AG con TWZ2 frente a AE y AF

AG tarda **132 cuadros** en cargar MOTION completo y **91 cuadros** en restaurar los dos tramos antes del partido. Las peticiones equivalentes de AE y AF ocupan 151–152 y 100–101 cuadros, respectivamente. El destino de cada una contiene los 547.512 bytes originales. Las seis copias residentes, incluidos los dos puntos de comprobación de cada versión, dieron cero diferencias y el mismo puntero publicado.

## Intervalos del motor

| Intervalo nativo | AE | AF | AG | Reducción observada frente a AE y AF |
|---|---:|---:|---:|---:|
| Primer registro del kernel → salida del negro al logo Tecmo | 255 | 255 | 226 | 29 cuadros · 0,483817 s |
| Menú → salida del negro en selección | 445 | 445 | 426 | 19 cuadros · 0,316983 s |
| Vista previa → salida del negro en partido | 379 | 379 | 355 | 24 cuadros · 0,400400 s |

Las observaciones de RAM toman la primera muestra de salida del negro en el registro de sombra de color. En menú y partido el comienzo corresponde a la primera muestra con color_enable 83 y offset rojo 256. En arranque se usa la primera muestra del kernel, con contador cero. Los segundos se calculan a 60.000/1.001 Hz. El tiempo de LOADING y parte del inicio con el contador detenido quedan fuera de la primera medida. Los tres intervalos visibles requieren análisis separado de fotogramas de vídeo. Las parejas de equipos fueron [0,7] en AE, [0,15] en AF y [0,1] en AG. Los recursos de equipaciones y fondos variaron con cada rival. Los intervalos completos describen estas tres ejecuciones, cada una iniciada o reanudada desde su propia imagen.

## Peticiones idénticas

| Petición | Cuadros AE / AF / AG | Bytes útiles AE o AF → AG | Sectores completos AE o AF → AG | Bytes FIFO AE o AF → AG |
|---|---:|---:|---:|---:|
| MOTION completo | 151 / 152 / 132 | 466.312 → 294.620 | 228 → 144 | 466.944 → 294.912 |
| MOTION, restauración de dos tramos | 100 / 101 / 91 | 248.728 → 160.596 | 123 → 80 | 251.904 → 163.840 |
| TECMO.DAT | 43 / 43 / 14 | 15.812 → 15.812 | 12 → 8 | 24.576 → 16.384 |
| CEL_IN.DAT | 35 / 36 / 20 | 37.392 → 37.392 | 21 → 19 | 43.008 → 38.912 |

En selección, la lectura MOTION de AG contiene dos lotes de 128 y 16 sectores. El último lote termina 77 cuadros después de iniciarse la solicitud, frente a los 113/114 de AE/AF. Desde ese punto hasta que se completa la petición transcurren 55 cuadros, frente a 38. El trabajo adicional posterior a la transferencia consume parte del ahorro de CD. El tiempo neto mejora incluso en los extremos de muestreo, 131–133 cuadros en AG frente a 151–152 en AE y AF. Ese tramo posterior incluye descompresión, inversión del filtro, FNV y contabilidad. La traza carece de marcas internas para cronometrarlos individualmente.

En partido, la lectura de los tramos mantiene dos solicitudes de CD. AG lee lotes de 67 y 13 sectores, frente a 99 y 24. La duración completa queda entre 91 y 92 cuadros en AG y entre 100 y 101 en ambos anteriores. Para TECMO.DAT desaparecen cuatro lotes de directorio y para CEL_IN.DAT dos. En ambos casos AG sólo lee un lote de contenido y entrega el mismo número de bytes útiles.

## Comprobación de contenido y procedencia

En los estados MCA de selección y partido de cada imagen se comparó la región que empieza en 0x00200000, byte por byte, con el MOTION.DAT original. Las seis copias tienen 547.512 bytes y SHA-256 fa90cc203f727ecca1c07508625c7da18f264bff9b349896569dfbd7d508a24e. En las seis, la dirección 0x060764f8 contiene 0x002857f0, igual al entero big-endian de cuatro bytes en el desplazamiento 8 del original. Se verificaron también los bytes del kernel residente de cada estado frente a su kernel.bin congelado.

Se verificaron los hashes y tamaños de 194 archivos de AE, 194 de AF y 196 de AG, además del BIN referenciado por los recibos de captura, los registros de observación y los estados finales analizados. El JSON conserva las identidades, las horquillas de inicio y final, los contadores de CD, los LBA por lote y los SHA-256 de los estados.
