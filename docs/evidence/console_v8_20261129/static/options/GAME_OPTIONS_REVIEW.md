# Contrato de opciones para la interfaz de consola v8

## Conclusión de integración

Usar una interfaz propia dentro del programa principal, con las cuatro filas
solicitadas vinculadas a los índices **0, 1, 4 y 5** de su configuración real.
Después de guardar/aplicar esos valores, invocar la rutina original
**`0x0600506a`**. No hace falta modificar esa rutina ni sus tablas.

El `Game Assignments` original **no es una función disponible para llamar en
la imagen principal**: pertenece a un programa de servicio distinto. El bloque
EPR `0xe0000` está enlazado para `0x06004000`, la misma dirección que el juego.
Las cadenas EPR `0xf15xx` corresponden allí a `0x060155xx`; el menú empieza en
EPR `0xe0a04`, dirección enlazada `0x06004a04`. Su entorno gráfico, variables,
arranque y servicios pertenecen a ese otro programa. El encabezado EPR
`0xf30..0xf3f` confirma el destino/entrada `0x06004000`. Además, la inicialización
normal del juego borra el BSS que cubre la copia alta de ese bloque de EPR.

El informe reproducible `game_options_contract.json` pasa **68 comprobaciones
estáticas** sobre el EPR exacto y `PROGRAM.BIN` de v7. No ejecuta SH-2, Mednafen,
un menú nuevo ni una escritura de respaldo física.

## Identidad de las fuentes

- Repositorio leído: `/tmp/tecmo-title-select-worktree`, commit de continuidad
  `9f5922fdeb747fc736260fb351a4c00cffa9e6dd`.
- EPR World Cup: `epr20819.24`, 1.048.576 bytes, SHA-256
  `01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c`.
- Programa combinado v7: SHA-256
  `404e1df0c28be555b7c129cfc258aaeff17c10441b8a3534b2b7ee457f92ae8c`.
- El JSON incluye hashes de los cuatro módulos actuales relevantes y bytes
  previos para las comprobaciones. Los desensamblados completos generados son
  material temporal de investigación; no son necesarios para publicar el contrato.

## Datos, valores y defaults

El perfil ST-V nativo está en la ventana privada: ID de dos bytes en
`window+0x19c`, seguido de **ocho bytes de configuración en `window+0x19e`**.
Con la ventana actual `0x06003d00`, los ocho bytes están en
`0x06003e9e..0x06003ea5`. Usar el símbolo de la ventana en código nuevo evita
introducir una dirección fija innecesaria. El slot lógico es 0 y se conserva
el ID `1a01`.

Los ocho defaults proceden directamente de **EPR `0x0f48..0x0f4f`**:
`01 01 01 01 01 01 00 00`. Coinciden con el perfil actual de
`twc_input_init`; no son valores deducidos de una captura.

| Índice | Fila original / propuesta | Valores válidos por índice | Default | Destino derivado en el juego |
| --- | --- | --- | --- | --- |
| 0 | Difficulty | 0 Easy, 1 Normal, 2 Hard, 3 Very Hard | Normal | byte `06076520` |
| 1 | Game Time / **Play Time** | 0 60 s, 1 90 s, 2 120 s, 3 150 s | 90 s | word `06076522` |
| 2 | Extend Time for Person — conservar | 0 0 s, 1 30 s, 2 60 s, 3 90 s | 30 s | word `06076524` |
| 3 | Time Count — conservar | 0 54, 1 60, 2 66 actualizaciones por unidad | 60 | word `06076526` |
| 4 | V Goal Extra / **Extra Time / V-Goal** | 0 Off, 1 30 s, 2 60 s | 30 s | word `06076528` |
| 5 | P.K / **Penalty Shootout** | 0 Off, 1 Sudden Death, 2 5 Kick & SD | Sudden Death | byte `0607652a` |
| 6 | Selector oculto World Cup/World Soccer — conservar | 0 World Cup, 1 World Soccer | World Cup | byte `0607652b` |
| 7 | No consumido por la rutina de aplicación — conservar | byte existente, default 0 | 0 | ninguno |

Los textos originales están en EPR `0xf15c4..0xf1617`; los valores visibles
en `0xf184c..0xf1914` y las tablas de punteros en `0xf1a84..0xf1ae3`.
El menú de servicio limita los índices 0/1/2 a 0..3 y 3/4/5 a 0..2;
no debe aceptarse índice 3 para los últimos tres aunque algunas tablas
numéricas tengan una cuarta entrada duplicada. Esas duplicaciones son parte
del código original, no valores adicionales de interfaz.

Las cuatro tablas numéricas del programa principal son:

| EPR / dirección en juego | Valores `u16` big-endian | Bytes previos |
| --- | --- | --- |
| `64fa2` / `06064fa2` | 60, 90, 120, 150 | `003c005a00780096` |
| `64faa` / `06064faa` | 0, 30, 60, 90 | `0000001e003c005a` |
| `64fb2` / `06064fb2` | 54, 60, 66, 66 | `0036003c00420042` |
| `64fba` / `06064fba` | 0, 30, 60, 60 | `0000001e003c003c` |

`Default` puede copiar los ocho bytes de la cabecera a la edición de opciones.
Si la interfaz mantiene los campos no expuestos, su política inicial debe
conservar 2=1, 3=1, 6=0 y 7=0. Esto deja las reglas originales de dos jugadores,
velocidad del reloj y título intactas. CRT Adjust necesita su estado propio;
ninguno de estos ocho bytes es un desplazamiento de imagen.

## Cuándo se aplican y consumen

### Aplicación

La inicialización normal hace `BSR 0600506a; NOP` en `0600408e`
(bytes `b7ec0009`). La rutina `0600506a..060050f7`:

1. Reserva ocho bytes temporales en su pila y llama al servicio `634` para
   copiar la configuración del slot actual.
2. Enmascara/traduce los índices y escribe las variables indicadas arriba.
3. Deriva además `0607652c` desde el bit `0x40` de la configuración de sistema;
   no lo toma de los ocho bytes de opciones.
4. Restaura PR, R14 y SP, sin ceder al planificador ni cargar archivos.

El cuerpo de 142 bytes conserva los mismos bytes en PROGRAM v7. Su entrada
esperada es `2fe64f227ff8d23d6ef36322430b64e3`; su salida,
`7f084f26000b6ef6`. Las dos referencias de datos pertinentes ya están
reubicadas por el preparador existente:

| Literal EPR | Original | PROGRAM v7 |
| --- | --- | --- |
| `5168` | `06000634` | `06003d34` |
| `5198` | `06000798` | `06003e98` |

La integración de `Save & Exit` puede escribir los ocho bytes validados en la
ventana privada y llamar a esta rutina desde la tarea de Options, antes de
entrar a New Game. No se necesita un parche nuevo dentro de `506a` ni cambiar
el consumidor del partido. No basta con cambiar la ventana privada si no se
vuelve a llamar: el juego conserva los valores derivados desde el arranque.

Para cargar una configuración persistida al iniciar, hacerlo **después** de
`twc_bridge_init` y **antes** de saltar a la entrada original; el primero
sobrescribe el perfil con defaults y el juego original borrará su propio BSS.
La ventana privada sí sobrevive a ese borrado y será leída por el BSR de inicio.

### Play Time, extensión para dos personas y prórroga

La rutina de preparación de periodo `0600ec76` asigna el contador actual
`W0607654e` en `0600ec94..0600ecbe`:

```text
si B06076548 == 0:
    match_timer = game_time (W06076522)
    si W06097148 == 3:       # máscara de jugadores P1 | P2
        match_timer += extend_for_person (W06076524)
si no:
    match_timer = v_goal_extra (W06076528)
```

Por tanto, con defaults, una partida normal de un jugador empieza con 90;
con ambos jugadores seleccionados, la configuración añade 30. Cambiar
`Extra Time / V-Goal` no debe cambiar `Extend Time for Person`: son campos
diferentes y consumidores distintos.

La ruta `0600d210` omite la prórroga cuando su duración traducida es 0.
En caso contrario incrementa el estado de periodo y llama a `0600ec76`.
El bucle `0600d26a..0600d284` comprueba tanto el empate como el contador de
periodo: puede terminar la prórroga al cambiar el marcador.

### Time Count

`0603db2c` lee `W06076526`. La lógica `0603db4c..0603db60` decrementa el
subcontador `W060708f2`, lo recarga con ese valor al agotarse y descuenta una
unidad de `W0607654e`. Conserva los predicados originales de juego activo y
actualización. Los textos de servicio son `54/60sec`, `1sec` y `66/60sec`:
con índice 1 son 60 actualizaciones por unidad. Son unidades nominales del
juego; este análisis estático no establece cuánto tarda físicamente una
unidad durante carga síncrona o con un emulador lento.

### Difficulty y Penalty Shootout

Los consumidores de dificultad incluyen `0603ea5c` y `0603f7ac`; cargan
el byte derivado y lo usan para indexar las tablas originales de comportamiento.
No procede sustituirlo por una dificultad sintética propia de la UI.

La resolución de empate lee la opción P.K en `0600d1ac`, `0600d2b4`,
`0600d404` y `0600d444`. El índice 2 activa el tramo inicial de cinco
lanzamientos; el índice 1 selecciona la comprobación de muerte súbita en la
ruta posterior. Los nombres y rangos de la UI pueden conservar exactamente
los enumerados originales, sin alterar las rutinas de penaltis.

## Guardado real y separación del antiguo servicio

`twc_backup_init` pone a cero toda la estructura `TwcNativeBackup` en cada
arranque. Sus 512 bytes de juego, 32 de estadísticas y acumuladores son
**RAM privada volátil**. `twc_input_init` también vuelve a establecer el
perfil por defecto. No hay guardado Saturn entre arranques en v7.

El menú de servicio original guarda sus ocho bytes a través del slot ST-V
`630` (`EPR e0c78..e0c7f`). En el kernel actual ese slot apunta a
`twc_trap_630`; también se usa como destino explícito de rechazos RTC.
Por ello la nueva opción no debe llamar a `630` ni reutilizar la transición
de salida del overlay. El guardado BIOS Saturn que implementa el autor
principal debe ser una operación separada, con error real y confirmación
solo después de un guardado exitoso. Aplicar a la RAM y persistir son dos
pasos distintos.

## Repetición

```sh
python3 audit_game_options.py \
  --repo /ruta/al/repositorio \
  --epr /ruta/epr20819.24 \
  --program /ruta/al/build_v7/cd/PROGRAM.BIN \
  --output /ruta/nueva/game_options_contract.json
```

`--program` es opcional para el contrato del EPR; con él se comprueban además
el cuerpo intacto de aplicación y las dos referencias reubicadas. Conservar
el resultado original y escribir el análisis de cualquier build posterior en
otro archivo. No se ha modificado ningún archivo de producción ni ejecutado
el emulador durante esta investigación.
