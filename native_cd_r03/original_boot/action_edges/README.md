# Retención de acciones — perfil v5

Este componente amplía la retención de START a A/B/C/START de ambos jugadores.
Se selecciona explícitamente con `--start-edge-latch --action-edge-latch`,
junto al publicador nativo. Sin la segunda opción se conserva el perfil v4.

## Contrato

El productor se ejecuta una vez después de un tick nativo satisfactorio.
Lee los flancos frescos de P1/P2 en `06003e0c/06003e14`, incluidos los START
duplicados por el publicador original. El consumidor se ejecuta al terminar
el snapshot original `060043e4`, a través del único parche en `060044e6`.

| Botón | Bit privado | Bit de juego por jugador |
|---|---:|---:|
| A | `0001` | `0400` |
| B | `0002` | `0100` |
| C | `0004` | `0200` |
| START | `0400` | `0800` |

La palabra pendiente conserva el alias `report + 68`: P1 ocupa la mitad alta
y P2 la baja. Su máscara v5 es `0x0f000f00`; **no tiene el significado v4**,
que solo usa `0x10/0x20`. El reporte v5 sigue midiendo 208 bytes y no añade
BSS. En fase terminal 255, esa palabra vuelve a ser el registro R1 atrapado.

El consumidor sustituye únicamente los bits de la máscara y conserva los
demás bits del snapshot original. La sustitución evita una segunda entrega
procedente de una copia SGL retrasada. Lee, entrega y borra el pendiente
con interrupciones enmascaradas, restaurando el SR completo. El tail de
12 bytes mantiene el epílogo original y PR. Cruceta, repetición, créditos y
lógica de juego conservan sus caminos originales.

Cada botón se entrega como máximo una vez en el siguiente snapshot. Mantener
pulsado no crea nuevos flancos. Pulsaciones iguales anteriores al snapshot
se fusionan; diferentes botones conservan su presencia, no su orden. El
componente no conoce escenas: un flanco puede llegar al contexto posterior a
una carga. No implementa caducidad ni una cola ordenada.

## Identidad y presupuesto

El alias ELF `twc_action_edges_profile` identifica este productor sin emitir
código ni almacenamiento. El preparador rechaza perfiles cruzados, verifica
el alias, la máscara del consumidor y las direcciones privadas, además del
tail, los bytes originales del sitio de parche y las fronteras del linker.
El enlace integrado mide 84 bytes de productor + 48 de consumidor + 12 de
tail: 36 bytes más que START solo. El residente inicializado mide 9.096 bytes
y termina, incluida BSS, en `06003c84`, con 124 bytes libres hasta `06003d00`.

## Pruebas

`test_action_edges.c` utiliza el publicador nativo real y un sustituto mínimo
de las lecturas/escrituras de hardware. Comprueba las 256 combinaciones de
ambos jugadores, pulsación y liberación completas durante 120 ticks sin
snapshot, botones mantenidos, paquetes SGL retrasados, bits ajenos,
coalescencia, eventos nuevos después del reconocimiento y restauración de SR.
El componente START anterior falla este contrato; el nuevo pasa 7.155
aserciones en 268 casos. Se incluye en `tools/check_sources.py`.

La compilación con la opción nueva desactivada conserva byte a byte KERNEL,
TRANSFER y PROGRAM del checkpoint v4. Las pruebas con un objeto v4 y opción
v5, y con objeto v5 y opción v4, se rechazan. Cada ejecución emulada debe
arrancar v5 de nuevo y conservar su manifiesto exacto: un estado v4 contiene
el residente anterior y no acredita el candidato.

Los resultados concretos de emulación y sus límites se registran en
`docs/RETENCION_ACCIONES.md`. Las pruebas de host y enlace no sustituyen una
prueba de control dentro del juego ni una prueba en Saturn física.
