# Revisión estática independiente del enlace CD/MODE v9.4

ELF `8dc4f112acc1bce33562f65efc04c159a9993d4589d8de7ca7451a4e5b4f9001`, PROGRAM `9271de96ccbf36169e4540648c5a22250008a1fbdcc7cc6b79d3722fbca647ac`, KERNEL `fcec54c2b42d00564872dfff71cbb5113239fdd8147d8c03f7a02e26a9bc643e`, TRANSFER `95201e6103330e36006716dcf5129307f2f1d1b747e53c077989e52d9f6557da`. Inspección de los archivos ya enlazados, sin compilar ni ejecutar el juego.

## Instalación, fronteras y primeras llamadas

El prefijo de TRANSFER de 84 B coincide con la secuencia auditada. Enmascara interrupciones, purga la caché, copia 0x3e000 longs de 00200000 a 06004000 y después salta a 06000d00. La palabra del trampoline en +8 apunta a 002ff054, el kernel_boot transitorio. Antes de twc_bridge_init ese cuerpo instala el runtime desde el carrier de PROGRAM y limpia sus BSS/reservas. Se han cotejado las cuatro secciones completas del ELF con sus exports y con sus bytes reales en PROGRAM:

- .console_fs_init: 06009620..060096bc (156 B)
- .console_fs_protected: 06009770..06009884 (276 B)
- .console_statistics: 06006c64..06006d1a (182 B)
- .console_capa_tail: 06009af8..06009b10 (24 B)

El runtime enlazado y su carrier en PROGRAM también coinciden íntegros. El borrado inicial del BSS original abarca 060764d0..06100000, por encima de los cuatro fragmentos de código/datos nuevos. El array fast_names (312 B) está en el KERNEL instalado en 06003620. El kernel acaba en 06003cf8, con 8 B libres, y el runtime en 002f6ffc, con 4 B libres.

**Orden de servicio.** El bootstrap llama a jo_fs_* para traer KERNEL, BOOTPG y TRANSFER. El primer consumidor de código recolocado es kernel_boot→twc_bridge_init, ya terminada la copia completa. El propio bridge llama a twc_pad_init. El SH-2 original sólo entra después. Sus saltos de las entradas ACCT/CAPA van a wrappers del kernel y éstos llaman a load_table, que llama a twc_transport_unpack. El lector de sectores usa twc_cd_hw_read_sectors al buscar el sector PVD/directorio o procesar la ruta de lectura de sectores completos. El arranque Jo no invoca ese lector. El literal STREAMS.BIN sólo se alcanza desde twc_transport_unpack y reside en el tramo de CAPA ya instalado, debajo del BSS original.

## Palabras enlazadas verificadas

| Consumidor | Palabra en ELF | Destino leído |
|---|---:|---:|
| _twc_kernel_boot | 002ff1dc | 06009808 |
| _twc_bridge_init | 06009878 | 06006cfc |
| _twc_load_acct_table | 06000dd0 | 06009770 |
| _twc_load_capa_table | 06000e00 | 06009770 |
| _sector | 060017f8 | 060096a8 |
| _twc_cd_read_at | 06001b44 | 060096a8 |
| _twc_cd_hw_read_sectors | 060096b4 | 06002150 |
| _load_table | 060097f4 | 002f6ad4 |
| _twc_motion_reuse | 002f6eb0 | 002f6ad4 |
| _twc_transport_unpack | 002f6b80 | 06009b04 |
| _fast_slot | 06001948 | 06003620 |
| _twc_transport_unpack | 002f6ba0 | 002f6948 |
| entrada EPR 06009ac8 en PROGRAM | 06009ad0 | 06000db8 |
| entrada EPR 06009aec en PROGRAM | 06009af4 | 06000de8 |
| entrada EPR 06009614 en PROGRAM | 0600961c | 06000d0c |

Las referencias nuevas en los objetos son R_SH_DIR32; el código usa literales PC-relativos contenidos en su propia sección. Se comprobaron los valores absolutos resueltos arriba, incluido el puntero al texto STREAMS.BIN y el wrapper del lector hacia su implementación exacta. La comparación completa del export prueba también la colocación de esos literales y de sus consumidores en PROGRAM. El comprobador de prepare_payload rechaza solapamientos y salidas de la reserva de cualquiera de los cuatro servicios. El literal no figura en su nuevo diccionario de símbolos porque GCC no le da nombre propio; la igualdad ELF→export→PROGRAM y el puntero de twc_transport_unpack sí se han comprobado en este enlace.

Resultado estático favorable en esta identidad CD/MODE. No atribuye al ISO fallido una ejecución, ni sustituye la comprobación independiente del ELF/PROGRAM propios de SAROO.
