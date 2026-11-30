# Recuperación y optimización v9 — 30 de noviembre de 2026

## Estado verificable

La base duradera es `main`, commit
`3bd225f76aa2fb7c09680fa580d398cb1ab4a6cc` (v8).
El entorno temporal que contenía los candidatos v9 B–G se reinició antes de
publicar sus fuentes y artefactos. No se conserva una copia de esos discos ni
sus capturas. Sus hashes y mediciones recordados son datos históricos, no
pruebas de la reconstrucción actual.

Esta rama reconstruye las funciones v9 y ejecutará pruebas nuevas sobre sus
propias imágenes. No se reutilizarán las identidades anteriores para un disco
reconstruido. Se guardan checkpoints de fuentes durante el trabajo.

## Trabajo autorizado

1. Pantalla arcade LOADING y progreso real en arranque y cargas del juego.
2. Aviso `P2 Press Start` en amarillo/naranja.
3. Start pausa; RESUME continúa; RETURN TO TITLE vuelve al título.
4. A+B+C+Start vuelve al título; una nueva pulsación allí vuelve a BIOS.
5. Mejorar las tres esperas pendientes: cambio de equipación del selector,
   selección de equipo a vista de juego, y negro de transición de vídeo inicial.

El usuario pide el paquete completo BIN/CUE **después** de estas mejoras y
su validación. No hay una nueva entrega cerrada en este checkpoint.

## Reservas que se mantienen

Kernel `06000d00..06003d00`, ventana ST-V `06003d00..06004000`;
programa original `06004000..060fc000`; ACCT termina en `002f6648`;
CAPA ocupa `002f7000..002ff000`. El runtime reconstruido sólo podrá ocupar
`002f6648..002f7000`; scratch CD reutiliza TRANSFER, ya consumido, en
`002ff000..002ff800`. Cualquier nueva caché necesita justificar su vida y
su ausencia de solapamientos con datos originales.

## Verificación pendiente

Compilación, preimágenes de parches, mapa y límites, contratos del lector,
arranque nuevo en Mednafen, tiempos de transiciones con las mismas cargas,
pausa/reanudación, regreso al título/BIOS y dos jugadores. La validación
física Saturn/MODE corresponde al usuario y seguirá identificada por separado.
