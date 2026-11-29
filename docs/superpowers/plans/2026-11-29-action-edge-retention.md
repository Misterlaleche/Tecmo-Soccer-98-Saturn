# Retención de A/B/C/START: plan y contrato

## Objetivo autorizado

Entregar una imagen BIN/CUE candidata para Saturn con MODE que conserve las pulsaciones breves de A/B/C durante una carga síncrona. Mantener reproducible el perfil anterior y distinguir pruebas de host, ejecución emulada y hardware físico.

## Restricciones e interfaces

- Base de trabajo: `fbe9e812b7c4d7e443db76cb8695766626495af0`.
- Reserva residente inmutable: `0x06000d00..0x06003d00`; ventana privada hasta `0x06004000`.
- Productor: una llamada tras cada tick nativo satisfactorio, leyendo flancos nuevos de P1/P2 en `0x06003e0c/0x06003e14`.
- Consumidor: el único epílogo original parcheado en `0x060044e6`; sustituye solo A/B/C/START en `0x06077f6c`, conserva el resto y reconoce el pendiente bajo máscara de interrupciones restaurando SR completo.
- Pendiente: palabra existente en reporte +68, sin BSS nueva. Máscara de juego `0x0f000f00`, P1 alto/P2 bajo. Versión nueva **5**, 208 bytes; v4 conserva su significado anterior.
- Contrato temporal: una entrega por botón en el siguiente snapshot original; mantener pulsado no repite. Pulsaciones iguales se fusionan, botones distintos no conservan orden. No se inventa un detector de escena ni caducidad; el contexto posterior a la carga puede recibir el flanco.
- Nueva opción explícita `--action-edge-latch`, dependiente de `--start-edge-latch`; la opción desactivada debe conservar los bytes KERNEL/TRANSFER/PROGRAM anteriores.
- Un estado previo v4 no sirve para arrancar o acreditar v5. Arranque nuevo obligatorio.

## Task 1: contrato y perfil de compilación

1. Ejecutar el control de fuentes previo: 1001 archivos y ocho contratos existentes.
2. Ejecutar la prueba de acciones contra el componente START actual; debe fallar por pérdida de A/B/C.
3. Promover el componente medido a producción, añadir selección explícita y un marcador de perfil enlazado sin almacenamiento adicional.
4. Añadir el contrato de acciones al control de fuentes usando el componente real; comprobar 256 combinaciones de ambos jugadores, carga simulada, ausencia de duplicados, bits ajenos y SR.

Expected: control negativo falla por la aserción del contrato; componente nuevo supera 7155 aserciones/268 casos sin cambiar el contrato START histórico.

## Task 2: preparación y diagnóstico v5

1. Hacer explícitos el perfil v5, máscara y representación en manifiesto y esquema.
2. Rechazar discrepancias entre opción y objeto enlazado; conservar comprobaciones de bytes originales, ABI y único parche del epílogo.
3. Adaptar inspectores a v5 sin reinterpretar v4 ni el registro R1 de una trampa terminal.
4. Probar lectura de perfiles válidos y rechazo de mezclas mediante fixtures de reporte, y mantener verificaciones de identidad del disco/kernel.

Expected: v4 sigue significando pendiente START `0x30`; v5 significa acciones `0x0f000f00`; combinaciones incoherentes se rechazan.

## Task 3: enlace y ejecución nativa emulada

1. Reconstruir primero el perfil anterior aislado y comparar los tres payloads con sus hashes históricos.
2. Guardar ese resultado antes de construir v5. Comprobar mapa real, exportaciones, bytes del consumidor, presupuesto y disco.
3. Arrancar v5 desde cero con BIOS auditada y sin cartucho RAM. Inyectar solo eventos de mando por SDL y preservar cada estado junto a su imagen.
4. Comprobar crédito/START, menú, aceptación antes de timeout y entrega/consumo de una pulsación durante lectura cuando pueda observarse. Verificar A/B/C y direcciones en los límites que permita demostrar el juego.

Expected: identidad coherente, cero errores/trampas, reserva intacta y ninguna afirmación de hardware físico. Si una acción no queda acreditada, declararla pendiente sin convertir un log SDL en prueba de gameplay.

## Task 4: revisión y entrega

1. Revisión independiente del diff, ABI y evidencias.
2. Actualizar ESTADO, receta de reproducción y manifiesto de fuentes; ejecutar los contratos finales.
3. Guardar código y evidencia compacta en GitHub bajo la autorización existente.
4. Empaquetar BIN/CUE, hashes e instrucciones de prueba física; guardar el candidato y checkpoint privado de forma durable.

Expected: candidato descargable y recuperable, revisión y verificaciones documentadas, límites explícitos y sin atribuir pruebas a una Saturn real.
