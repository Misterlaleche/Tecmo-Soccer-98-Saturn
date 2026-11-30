# Tecmo World Cup ’98 v9.3 — SAROO

Imagen AF con perfil SAROO propio, 30 de noviembre de 2026.
Port del programa original ST-V a Sega Saturn. Esta imagen está verificada en
Mednafen; su prueba física con este BIN exacto queda pendiente.

## Uso

Descomprime el ZIP y conserva juntos `TecmoWorldCup98.bin` y
`TecmoWorldCup98.cue` dentro de `SAROO`. El CUE ya apunta al BIN correcto.
Usa esa pareja en tu flujo habitual de SAROO.
En Mednafen abre el archivo CUE. No mezcles el BIN de un perfil con el CUE o
las capturas de otro.

Cada BIN tiene 17.374.224 bytes. SHA-256 de esta imagen:

`a0f4113cb75a5980f7d590414344a3d4b89c9f17aafa15ac5d3d566bace590ce`

El paquete incluye sumas y recibos de validación. El nombre de distribución
no modifica el contenido del freeze técnico. El perfil SAROO se compila por
separado; no es una copia renombrada del CD/MODE.

## Qué mejora

- El LOADING inicial medido baja de 4,57 a 3,17 segundos en la comparación
  controlada del transporte de arranque. Sigue siendo el único LOADING.
- El negro previo al partido se observa en 6,34 segundos frente a 8,91 s
  en la referencia histórica de este perfil. Son ejecuciones distintas;
  no se atribuye toda la diferencia a una sola mejora ni a hardware físico.
- Se comprimen el programa de transporte inicial y las tablas ACCT/CAPA.
  MOTION reutiliza sólo tramos residentes verificados y comprueba el recurso
  completo al finalizar. Su recarga medida pasa de 466.312 a 248.728 bytes
  útiles copiados, sin relleno de sectores, y de 158 a 100 cuadros, con el
  contenido original exacto. El FIFO pasa de 228 a 123 sectores.
- La música de demo repite aproximadamente cada 59,42 segundos hasta el final
  del montaje. Se detiene al terminar o al salir con START. Los enlaces
  conservan unos 129 milisegundos de silencio digital.

Los tiempos se midieron en Mednafen. La guía técnica del respaldo separa
comparaciones controladas de observaciones históricas. Ninguno representa
una medida de tu Saturn, MODE o SAROO reales.

## Controles conservados

START en el título abre New Game / Options, sin monedas ni créditos.
Options conserva dificultad, duración, V-Goal, penaltis, CRT Adjust y guardado
en memoria interna. Durante el partido, START del jugador activo abre PAUSED.
RESUME continúa; RETURN TO TITLE vuelve al título. La música sigue durante
la pausa mientras reloj y jugadores permanecen detenidos.

A+B+C+START vuelve al título. Suelta los botones y repite desde el título
para entrar en la BIOS. START de P2 permite incorporarse. P2 Press Start
mantiene su color amarillo/naranja. La pulsación que abre el menú se suelta
antes de confirmar New Game.

## Verificación y límites

Este perfil tiene 20 capturas con identidad/procedencia comprobadas,
siete casos de controles, una demo completa auditada mediante 27 condiciones
de continuidad y 16 de comportamiento, y seis casos breves de audio.
Se verificaron césped/líneas, marcador y salida al reproductor de CD de BIOS.
Los dos perfiles llegan a estado de partido con P1 y P2 activos.
Las rutas adicionales de nueva partida con cambio de equipo y timeout se probaron en AE; no se atribuyen aquí a AF.

Pasan 52 grupos de host. Una búsqueda general adicional dio 213 pruebas
correctas y siete errores por ausencia de un fixture histórico; no se oculta
ese resultado. Las demos largas conservaron un rechazo heurístico del helper
genérico y se aceptaron por una auditoría independiente, sin modificar sus
recibos. El respaldo contiene el detalle.

Persisten unos 5,42 segundos casi negros entre el loader y Tecmo y 6,34 s
antes del partido en estas grabaciones, además de una franja blanca derecha
de un único cuadro previa al LOADING. La entrada menú → selector contiene
unos 7,46 s casi negros. El césped y el marcador se revisaron al iniciar el
partido; falta comprobar todos los estadios, un partido completo de dos jugadores y escuchar
cada voz/efecto contra el arcade. No hay prueba física de esta imagen.

## Recuperación

La entrega incluye por separado un ZIP incremental de código y un archivo
comprimido de evidencias con freezes, estados, vídeos y PCM. La guía
`docs/CONSOLE_V9_3.md` del código desarrolla cambios, mediciones y reconstrucción.
La subida del checkpoint a GitHub fue bloqueada por revisión automática de
autorización; el respaldo local entregado permite recuperar los cambios sin
dar por hecha su publicación remota.
