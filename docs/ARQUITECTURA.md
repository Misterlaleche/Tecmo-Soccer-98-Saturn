# Arquitectura del port

El lanzador Jo Engine sirve para arrancar desde CD y preparar el traspaso. Después, un kernel pequeño mantiene los servicios requeridos por el programa SH-2 original. El motor conserva su distribución de código y datos; los parches se aplican únicamente sobre bytes cuyo contenido e instrucciones de referencia se han verificado.

## Memoria

| Rango | Uso |
|---|---|
| `0x06000000..0x06000b00` | Servicios retail preservados antes de entrar en el motor |
| `0x06000d00..0x06003d00` | Código, datos y estado del kernel residente |
| `0x06003d00..0x06004000` | Ventana privada equivalente a los servicios/datos ST-V `0x600..0x900` |
| `0x06004000..0x060fc000` | Copia completa de `EPR[0x4000..0xfc000)`: 992 KiB |
| `0x00200000..0x002f8000` | Preparación del programa y espacio temporal para tablas/lecturas |
| `0x002fe000` | Informe del cargador |
| `0x002fef00` | Pila de transición |
| `0x002ff000` | Código de transferencia |

El propio arranque original borra `0x060764d0..0x06100000` como BSS. Por eso la copia completa inicial y la identidad posterior de las regiones inicializadas se verifican en fases distintas.

## Parches y servicios

Las referencias demostradas a servicios/datos específicos ST-V se desplazan `+0x3700` hacia la ventana privada. Las entradas comunes de BIOS Saturn, entre ellas `0x248`, `0x250`, `0x280`, `0x300`, `0x320` y `0x344`, se conservan.

El adaptador de filesystem sustituye tres entradas originales: inicialización `0x06009614`, lectura normal `0x060096bc` y lectura protegida `0x06009764`. El lector de CD accede directamente al controlador, con una memoria temporal de 2 KiB, comprobación de capacidad y búsquedas ISO9660 acotadas.

Las tres salidas protegidas demostradas, `TECMO.DAT`, `TITLE_W.BIN` y `TITLE_S.BIN`, se preparan fuera de Saturn. Los otros 231 recursos se exportan tal como aparecen en orden de CPU. Su clasificación de protección sigue sin establecerse y no se asume que todos puedan tratarse del mismo modo.

## Reset, entrada y respaldo

El servicio `0x628` reconstruye el estado retail necesario después del cargador, restaura vectores y callbacks antes de que el programa original sobrescriba memoria usada por Jo, y verifica sus precondiciones. El motor instala después su pila, GBR y bucle propios.

El servicio `0x610` lee mandos digitales Saturn, ejecuta las transiciones de entrada/créditos y publica una sombra JAMMA para el empaquetador SGL original. La sombra tiene 12 bytes, usa polaridad activa baja y actualiza los desplazamientos 0/2/4/8/10. El reloj canónico es `TwcStvFrameState.clock_counter`; los servicios de tiempo deben compartirlo.

Los servicios `0x63c/0x644/0x674` usan un bloque privado y volátil de 512 bytes de puntuaciones y 32 de estadísticas. Se conserva la convención big-endian y de bytes impares del bus original. Un bloque inicial de ceros falla deliberadamente el checksum, de modo que el propio juego inicializa sus valores por defecto. No se escribe en el backup físico de Saturn. La persistencia entre arranques sigue pendiente.

## Tablas y sonido

Dos adaptadores cargan `ACCT_TBL` y `CAPA_TBL` desde los fragmentos intactos del programa en CD, comprueban su FNV y llaman a los analizadores originales. Un puente de sonido traduce el bit del puerto arcade a los comandos Saturn `SNDON`/`SNDOFF`; mantiene el flujo de carga y las esperas del controlador original. La ejecución de estos caminos se debe confirmar por separado.

## Observación RTC durante CD

La tarea original de continuidad del reloj es cooperativa. El lector síncrono mantiene bloqueado su proceso mientras las interrupciones actualizan el RTC; el adaptador comprueba la identidad de esa continuación y el predicado original antes de leer y solo permite actualizar el R13 guardado tras completar lectura y FNV. Revalida identidad y antiguo R13 a la salida. La guarda original y su decisión permanecen; el perfil de diagnóstico redirige únicamente su envío destructivo a una trampa.

El perfil RTC con START y marcas de tiempo termina en `0x06003cd8` (40 bytes libres). Reduce instrumentación opcional y usa un registro de archivo con informe v4/208, conservando checksums. El campo de R0 sirve de contador RTC y el de R1 de latch START hasta que una trampa los reemplaza por registros reales. Compartir la espera SMPC y un lector big-endian conserva los contratos originales y recupera 108 bytes; no introduce un nuevo estado. ACCT tiene una ruta CD independiente aún sin envolver; la primera CAPA ocurre antes de que la guarda haya tomado su muestra inicial.

SGL calcula flancos cada VBlank y el juego copia esos flancos después de que vuelva su planificador. Una espera CD podía consumir el flanco de START. El productor añadido tras `0x610` retiene los bits frescos P1/P2 de la entrada nativa; el consumidor al final de la captura original sustituye únicamente la máscara `0x08000800` del paquete de flancos. El consumo conserva SR y se ejecuta con interrupciones enmascaradas. La sustitución evita una segunda entrega por la copia SGL retrasada. `run13` demuestra un inicio aceptado y el descuento exacto del crédito.

Para recuperar espacio se enlaza cada stub de servicio desconocido en su propia sección. El perfil completo conserva `0x630` (traza RTC) y `0x688` (siguiente dependencia de tiempo); cada destino de salto se comprueba sobre el binario enlazado. El preparador sigue admitiendo manifiestos antiguos con la tabla indexada.

`--timing-begin` vincula el slot `0x688` al subconjunto `0x00/0x10/0x11`, que escribe las marcas de sesión/P1/P2 en `0x06003f40/3f30/3f34`. Los alias enlazados señalan al reloj canónico (`frame+36`) y al error existente del respaldo (`backup+548`); no reservan memoria adicional. Un slot inválido o cualquier comando no cubierto acaba en el stub `0x688`, conservando el selector y el retorno originales. La acumulación posterior de estadísticas sigue pendiente.

En TEAM SELECT las continuaciones revelan que el contador de muestras físicas deja de avanzar mientras crece el de SMPC ocupado. El botón sí alcanza el periférico emulado en una captura mantenida. La investigación actual debe resolver ese límite del protocolo antes de atribuirlo a la traducción de botones o extender la retención de flancos.

## Evidencia

Los archivos `run.json` identifican el disco y el firmware ejecutados. Los estados Mednafen contienen la memoria realmente observada. `inspect_original.py` compara el kernel vivo, los parches, los informes y el punto de parada contra el manifiesto del mismo build. `snapshots/` conserva los metadatos de las configuraciones anteriores. La evidencia textual está en Git; los discos y estados binarios se conservan en los checkpoints de trabajo o se reconstruyen localmente.
