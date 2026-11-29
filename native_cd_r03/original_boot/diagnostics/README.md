# Progreso del motor y capas de entrada

`inspect_input_progress.py` lee estados reales existentes de Mednafen. No ejecuta
el emulador, inyecta eventos ni modifica RAM, estados, recibos o builds. Sirve
para distinguir el muestreo nativo del avance del bucle original durante cargas
y para observar un botón mantenido en cada capa de entrada.

## Uso

Desde la raíz del repositorio:

```sh
python3 native_cd_r03/original_boot/diagnostics/inspect_input_progress.py \
  RUTA_RUN_BASE RUTA_RUN_POSTERIOR \
  --build-dir RUTA_BUILD_CONGELADO \
  --output INFORME_NUEVO.json
```

Cada argumento puede ser un directorio de captura con un único
`emulator_state/**/*.mca`, o la ruta directa a un estado. También admite un
estado manual `.mc0` con su miniatura RGB24; la lectura comprueba dimensiones,
longitudes, secciones y campos sin cambiar sus bytes.

```sh
python3 native_cd_r03/original_boot/diagnostics/inspect_input_progress.py \
  RUTA_RUN_BASE RUTA_ESTADO_MANUAL.mc0 RUTA_RUN_FINAL \
  --build-dir RUTA_BUILD_CONGELADO \
  --output INFORME_MANTENIDO_NUEVO.json
```

El build debe contener `payload_manifest.json`, `build/kernel.bin` y
`build/kernel.elf`. Si el ELF exacto está en otra ubicación, se puede indicar
`--elf RUTA_ELF`. Los lectores auxiliares se importan desde este repositorio;
`--repo` permite seleccionar explícitamente otro checkout compatible. Sin
`--output`, el JSON se imprime por stdout. Un archivo de salida existente se
rechaza, nunca se sobrescribe.

## Identidad antes de interpretar

Las direcciones nativas se resuelven del ELF suministrado, sin offsets fijos de
v5. Se comparan símbolos y tamaños con el manifiesto, las secciones inicializadas
del ELF con el BIN y todos los bytes residentes inicializados con el estado
capturado. El programa rechaza una combinación de build y estado incompatible.

Los campos originales corresponden exclusivamente a Tecmo World Cup '98,
EPR `epr20819.24`, SHA256
`01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c`.
Además de exigir esa identidad declarada en el manifiesto, se comprueban hashes
de instrucciones originales en RAM para el orden del bucle, la captura de
entrada y la consulta de rumbo. El informe incluye las identidades del ELF,
BIN, manifiesto, estados, recibos, eventos y del propio inspector.

No se debe reanudar un estado v5 bajo otro disco/kernel para medir una corrección.
El build nuevo necesita sus propios checkpoints de escenas comparables.

## Qué se observa

| Grupo | Observaciones |
| --- | --- |
| Residente | Frames, muestras, ocupado, errores, reporte/fase, palabras pendientes según el perfil real, estado y contadores CD |
| Entrada | Serialización periférica sin asumir sus bits, pad nativo, puertos lógicos, sombra JAMMA, estado privado, registros SGL |
| Juego original | Held, pressed, previous_pressed y repeat; mapa de jugadores; equipos, selección, temporizadores y tareas |
| Actores | Índices P1/P2 acotados a23 entradas, bandera humana, puerto, rumbo, coordenadas crudas y frame de coroutine si su SP es válido |
| Procedencia | Hash del estado real, coincidencia con el recibo, fuente de reanudación, disco y secuencia de eventos con su estado completo/incompleto |

El contador original de iteraciones es el long big-endian en `0x060764d8`.
El planificador se llama en `0x0600417c`, la captura original de entrada en
`0x0600418e` y el incremento ocurre en `0x0600419e..0x060041a2`. Una tarea
síncrona puede impedir llegar a esa captura aunque VBlank siga leyendo el mando.

`game.active_task_index` lee el índice de tarea de16 bits en `0x0607828c`,
conforme a los `MOV.W` originales. El campo anterior `active_task_word` conserva
por compatibilidad la vista cruda de32 bits en esa misma dirección; no es el
índice. `previous_pressed` contiene el pressed anterior, no un valor released.

El contador nativo de frames cuenta entradas VBlank una vez instalado el
residente. No es un reloj de pared ni incluye el arranque Jo/retail anterior.
Para medir una transición hacen falta dos límites de escena observados; no se
convierte una duración solicitada al host en una duración emulada supuesta.

## Comparaciones y límites

Cada estado posterior se compara con el primero. Solo una pareja con recibos
coherentes, hashes reales coincidentes, fuente directa declarada, mismo disco y
kernel, salida limpia y contadores monótonos obtiene
`direct_resume_receipt_consistent: true`. No es una prueba independiente mediante
vídeo de exclusión de arranque fresco. Las diferencias crudas de parejas
invertidas, ramas distintas o arranques frescos separados se conservan, pero no
se clasifican como intervalos continuos verificados.

En una pareja coherente, frames nativos crecientes e iteraciones originales sin
cambio demuestran que el bucle no completó otra vuelta durante ese intervalo.
El PC enlazado, la fase y los contadores CD ayudan a investigar la causa; por sí
solo ese resultado no identifica la causa ni certifica una corrección.

La fase5 del reporte residente no garantiza que el motor esté libre de E/S.
Los adaptadores de tablas pueden estar dentro de `twc_cd_hw_read_sectors` sin
cambiar esa fase a4. Para identificar una escena disponible hay que comprobar
también el PC, la operación pendiente y la tarea original correspondiente.

`game.selection_gate`, byte original en `0x06079448`, describe una habilitación
temporal de selección/control de actores. El original lo borra en
`0x0600ec2a` al entrar en ciertas secuencias y lo activa en los helpers
`0x06015712` y `0x06015728`. Un valor0, incluso junto con actores sin bit humano,
no clasifica por sí solo una demostración ni una pérdida permanente de control:
puede corresponder a una secuencia posterior a un gol. La tarea, su pila, el
marcador, la imagen y el estado posterior deben concordar. Un SP acotado permite
leer un frame guardado; no garantiza que siga siendo el frame activo de una
tarea que está ejecutándose.

Un manual `.mc0` no figura automáticamente en el recibo de autosave del runner.
Su hash no se añade al recibo, y el inspector no convierte esa ausencia en una
reanudación verificada. Su procedencia puede documentarse aparte con un destino
nuevo, inventario de archivos copiados, evento de guardado, identidad del build
y contadores entre el origen y el autosave final.

Los eventos enviados a SDL no prueban acciones del juego. Del mismo modo, un
rumbo o unas coordenadas diferentes no atribuyen movimiento a un botón sin
comprobar el contexto y el flujo original. En particular, con posesión22 el
helper `0x0601c03a` usa lógica contextual de balón libre: no basta exigir
`held8000 → heading4000`, que corresponde a la rama con posesión distinta de22.
Los campos de actor son observaciones; este inspector no declara un pase,
disparo, victoria, cierre ni aceptación de selección.

## Validación del inspector

La validación local usa estados conservados reales: un intervalo v5 con112
frames nativos y cero iteraciones, otro con112 de cada uno, un kernel histórico
con símbolos desplazados, rechazo de build equivocado y de comparación invertida,
lecturas de actor acotadas y parsing de miniatura. La suite de siete pruebas y
sus fixtures privados se conserva en el archivo del experimento de diagnóstico.
No se añade una dependencia de MCA/ROM privados al gate de fuentes de un clone
nuevo. Las recetas de captura y las conclusiones de cada ejecución pertenecen a
su evidencia y no se aplican automáticamente a un estado desconocido.
