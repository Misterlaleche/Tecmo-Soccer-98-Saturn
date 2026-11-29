# Secuencia de trabajo después de R00

Este documento describe el trabajo pendiente. No afirma que sus hitos estén implementados ni sustituye la selección del hardware de destino.

## A. Cerrar la entrada original

- Verificar los cinco chips contra `research_hw/manifest.json` antes de construir una imagen completa.
- Aceptar nombres alternativos solamente después de identificar los bytes por tamaño y hashes.
- Mantener World Cup (`epr20819.24`) separado de World Soccer (`epr-20820.ic24`).
- Reconstruir el mapa con intercalado del programa, sus dos espejos contiguos y el intercambio de cada pareja de bytes de los MPR.
- Conservar la identidad del archivo de entrada y el resultado de cada transformación.

**Salida comprobable:** cinco coincidencias exactas y una imagen mapeada reproducible; un chip ausente o distinto impide declarar el conjunto completo.

## B. Fijar carga, entrada y servicios utilizados

R00 ya contrasta estáticamente la cabecera y el descriptor de carga principal con la BIOS ST-V USA. Faltan su comprobación en ejecución y la cobertura de todas las dependencias siguientes.

- Comprobar la transferencia de control original con el estado residente real.
- Separar el punto de entrada original de los saltos que otros proyectos realizan después de preparar manualmente un estado residente.
- Documentar los registros, pila, vectores y estado del segundo SH-2 requeridos.
- Localizar los accesos a BIOS, SMPC, I/O arcade, EEPROM y control del procesador de sonido.
- Registrar los accesos directos al cartucho y las transferencias DMA antes de proponer relocalizaciones.

**Salida comprobable:** mapa de segmentos y listado de dependencias con dirección, bytes y evidencia; cada dirección sugerida tendrá procedencia y nivel de certeza.

## C. Preparar la protección para la ejecución nativa

- Delimitar las funciones de pruebas de registro y las de transferencia de datos protegidos.
- Documentar argumentos y resultados de cada función antes de sustituirla.
- Capturar transacciones representativas del título, movimiento de jugadores y situaciones del partido.
- Validar secuencias, subclaves, tamaños y límites de descompresión.
- Evaluar precálculo de recursos frente a ejecución de una rutina local, en función de las transacciones realmente observadas.
- Exigir firmas originales exactas antes de cada parche; preservar una lista de cambios reversible.

**Salida comprobable:** comparación de resultados de transacciones conocidas y cobertura explícita de lo que no se ha validado. Un logotipo correcto no acredita por sí solo la lógica del partido.

## D. Construir el primer cargador según el destino elegido

### Si se prioriza SAROO

- Fijar revisión de hardware, disponibilidad de AA24 y versión de la interfaz MCU.
- Partir del transporte y las técnicas de HLE de `saroo-stv`, manteniendo su atribución.
- Crear un perfil propio; eliminar dependencias de parches de Baku Baku en el camino de Tecmo.
- Comprobar lectura y endianness del cartucho residente antes de saltar al juego.
- Preparar un mecanismo de diagnóstico y retorno; la instalación de firmware no está realizada en R00.

### Si se prioriza CD/MODE

- Medir el conjunto de trabajo por pantalla y durante un partido.
- Diseñar ubicaciones residentes y cargas de transición con presupuestos de memoria explícitos.
- Determinar si se requiere cartucho de RAM y especificarlo en el primer prototipo.
- Adaptar referencias y DMA preservando las restricciones de buses y la coherencia de caché.
- Comprobar las operaciones de lectura desde el soporte elegido antes de integrar las rutinas originales.

**Salida comprobable:** inicio del código original y primera pantalla identificable, con registros que indiquen qué servicios se han ejecutado. Una pantalla de diagnóstico propia no se etiquetará como juego convertido.

## E. Alcanzar un partido controlable con sonido

- Mapear las entradas arcade al mando Saturn y confirmar la correspondencia de botones en el juego.
- Verificar cambios de selección, saque, pase, tiro, portero y transiciones de estado.
- Validar carga de programa de sonido, muestras y órdenes antes de declarar música y efectos integrados.
- Contrastar menús, marcador, cámara y efectos con referencias del original.
- Recorrer situaciones que ejerciten la protección, incluidos los eventos del portero documentados como problemáticos en emulación.

**Salida comprobable:** una partida completa reproducible con registro de fallos conocidos, audio y controles comprobados. Ese hito no certifica automáticamente todo el torneo.

## F. Medir y empaquetar

- Separar refresco de pantalla, fotogramas distintos y actualizaciones de la lógica.
- Medir los períodos exigentes y las transferencias, incluyendo audio activo.
- Contrastar en Saturn real y anotar consola, región, cargador, cartucho y versiones.
- Crear BIN/CUE solamente cuando corresponda al medio elegido y describir exactamente lo que esa entrega ejecuta.
- Conservar fuentes, herramientas de reconstrucción, hashes, parches y evidencia sin duplicar innecesariamente SDK o ROM originales.

**Salida comprobable:** una entrega ejecutable identificada y reproducible, con medidas reales y límites descritos.
