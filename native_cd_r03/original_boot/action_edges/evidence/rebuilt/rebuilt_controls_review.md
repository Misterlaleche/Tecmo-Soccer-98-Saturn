# Controles reconstruidos: integridad y atribución inconclusa

**Integridad: 19/19. Atribución de la acción y el rumbo: inconclusa.** Este resultado no declara éxito ni fallo de acciones futbolísticas. Se revisaron seis capturas completas del BIN `c4127690f727b2f5c946ec4e04c3c1eb669c5a04d96d1237f306542ebf31560f`; no se ejecutó Mednafen ni se modificaron fuentes, imágenes o estados.

## Qué cambió respecto a las capturas perdidas

El nuevo `rebuilt/run42_match_video` controla al actor3 de campo, con temporizador del portero0 y comando3. Por tanto, ya no corresponde al experimento antiguo del portero. Desde ese mismo MCA, A (`100–400ms`) termina con actor4 y neutral con actor2; ambos están en la espera humana `0601c628`. No queda una pila específica de acción que permita atribuirla con el antiguo contrato. Los intervalos son112 y107frames.

Desde `rebuilt/run45_after_action`, D (`1000–1300ms`) y neutral terminan ambos con actor1 en `06026b12`. Los rumbos solicitados son `638e` y `5b4e`; ningún actor conserva `4000`, que es el resultado exacto de la tabla original para derecha con cámara0. Los intervalos son114 y111frames. Las diferencias finales no bastan para atribuir una distancia ni para excluir una respuesta transitoria ya concluida.

## Lo que sí queda verificado

Los seis MCA coinciden con sus recibos y conservan el mismo BIN, kernel inicializado y núcleo original con parches declarados. El informe es v5/208, fase5, error0,91lecturas. El muestreo avanza en cada frame sin ocupado ni error; el crédito y el inicio permanecen sin cambios. Cada par de ramas usa el mismo baseline exacto. Los logs verifican las pulsaciones y liberaciones SDL solicitadas.

El JSON adjunto conserva hashes, datos de actores, pilas, rangos de fuente, gates de integridad y gates de atribución observados como falsos. Estos últimos significan que no existe aquí el testigo exigido por aquel contrato, no que el mando haya fallado. Las pruebas nuevas de retención A/B/C durante CD tienen sus propios informes aprobados y permanecen separadas.
