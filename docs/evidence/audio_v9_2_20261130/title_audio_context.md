# Contexto estático del silencio en título

Esta comprobación responde al fragmento nuevo de título que registra tres segundos de silencio digital. No reproduce el juego ni interpreta ese silencio como un fallo. Examina el EPR World Cup verificado y el PROGRAM de W recuperado.

## Existe una puerta original de sonido asociada a las escenas de demostración

La función original `060049e8` conserva la siguiente condición antes de llamar al servicio de sonido `0605d6c8`:

```text
Si byte[0607650e] == 1 y byte[0607652c] != 1:
    retorna sin enviar el comando de sonido
En los demás casos:
    llama al servicio original
```

Varios wrappers de sonido vecinos tienen la misma condición. Las escenas originales que establecen scene3 y scene4 escriben 1 en `0607650e`; interpretar este mecanismo como control de sonido en demostración es consistente con ese uso, aunque no se ha buscado una etiqueta de menú en un manual externo.

El inicializador original `060050dc..060050ee` asigna `0607652c` a partir del bit `0x40` de la palabra originalmente ubicada en `06000798`. El port relocaliza ese puntero a `06003e98`. `input/twc_native_input.c:69` inicializa la palabra con `0x000808fd`, cuyo bit `0x40` está activado. **El perfil por defecto permite el envío de esos comandos durante la demostración.** No se ha encontrado una opción de sonido en demo expuesta por `console_settings.c` o por la UI de consola.

Para comprobar el caso concreto en el MCA del título conviene registrar:

- Byte `0607650e`: condición de escena que activa la puerta.
- Byte `0607652c`: permiso derivado del ajuste original.
- Palabra `06003e98`: ajuste de sistema, bit `0x40`.

Aquí no se ha leído ni alterado ese MCA; los valores anteriores describen el código y su inicialización.

## La espera de título no relanza una pista continuamente

La función original `06006bcc` establece `scene=1`, llama a la preparación gráfica del título `060051d4` y entra en una espera de hasta 300 iteraciones con consulta de entrada y yield. En el bucle `06006bf8..06006c12` no hay una nueva carga de banco ni una llamada periódica a los servicios de sonido inspeccionados. La función gráfica `060051d4` carga TITLE y crea su tarea de dibujo; no proporciona por sí sola evidencia de una música continua de título.

Por ello, un fragmento de tres segundos de título sin PCM **es compatible** con una pausa de presentación o con haber terminado un sonido puntual anterior. El código no permite afirmar por sí solo que esa sea la reproducción esperada en ese instante: falta relacionar el fragmento con los eventos de la secuencia completa y, si se quiere certificar fidelidad, con una referencia arcade.

## Integridad de la observación

Los bytes de `060049e8..06004a08`, `060050dc..060050f0` y `06006bcc..06006c28` en PROGRAM W son idénticos al EPR original. El literal de configuración en raw `05198` sí contiene la relocalización esperada `06003e98`. La auditoría no ha encontrado una modificación del port que convierta ese bucle de título en una reproducción continua o que añada una orden de mute a esos tramos.

Esta nota no afirma que se haya escuchado un jingle ni que la ausencia de sonido en una ventana temporal pruebe corrección o fallo del motor.
