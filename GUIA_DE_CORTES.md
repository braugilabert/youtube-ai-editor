# Guía de YouTube AI Editor

## Uso habitual

1. Copia el vídeo a la carpeta `input` y llama a la copia `video.mp4`. Guarda el original en otro lugar.
2. Haz doble clic en **Iniciar editor.bat**. El modo principal detecta voz, transcribe el contenido y valora los bloques para decidir qué conservar.
3. Espera al mensaje de vídeo generado. El resultado estará en `output/final_video.mp4`. Cada ejecución sobrescribe ese archivo: guarda una copia si quieres conservarlo.
4. Revisa el vídeo antes de publicarlo. Es un primer montaje automático y sus cortes pueden ser bruscos o perder contenido importante.

El editor intenta quitar pausas largas y fragmentos de poco interés. En momentos puntuados como importantes conserva más contexto alrededor de la voz. Los márgenes pueden recuperar parte de una pausa y unir fragmentos cercanos. Qwen valora la transcripción; **no ve la partida**, así que puede equivocarse, especialmente con acciones visuales sin comentario. El detector de voz tampoco distingue tu voz de otras voces o sonidos del juego.

## Recortar más o menos

Abre `config.py` con el Bloc de notas, cambia los valores indicados y guarda. Los cambios se aplican en la siguiente ejecución; no modifiques el archivo mientras el editor esté funcionando. Usa punto para los decimales, por ejemplo `0.8`.

- `IMPORTANCIA_MINIMA = 4`: la IA puntúa los bloques de 0 a 10. Se descartan los fragmentos de voz clasificados por debajo de ese valor, o que la IA marque para descartar. Sube a `5` o `6` para recortar más; baja a `3` para conservar más. La voz sin puntuación se conserva. El resultado depende de la valoración de la IA y no tiene una duración garantizada.
- `VOZ_PAUSA_MINIMA = 0.8`: duración aproximada de una pausa para separar las intervenciones detectadas. Prueba `0.5` para cortes más frecuentes o `1.5` para conservar pausas más largas.
- `VOZ_MARGEN_ANTES = 1.0`: segundos de contexto antes de cada intervención. Bájalo a `0.5` para recortar más o súbelo a `2.0` para conservar más acción anterior.
- `VOZ_MARGEN_DESPUES = 0.25`: segundos conservados después de cada intervención. Si se cortan finales de palabras, prueba `0.4`.
- `VOZ_SENSIBILIDAD = 0.5`: umbral de voz entre 0 y 1, sin incluirlos. Prueba `0.35` si se pierden voces suaves (también puede conservar más ruido), o `0.65` si reconoce ruido como voz (puede perder voz suave).

Para los momentos importantes, `IMPORTANCIA_ALTA = 7` define la nota a partir de la cual se aplica más contexto: `IMPORTANCIA_CONTEXTO_ANTES = 3.0` y `IMPORTANCIA_CONTEXTO_DESPUES = 1.0` son los márgenes totales aproximados, no se suman a los márgenes de voz. Por ejemplo, una escena destacada puede conservar hasta tres segundos antes de hablar. Si se solapan con otros fragmentos, se unen. Los umbrales deben cumplir `0 <= IMPORTANCIA_MINIMA <= IMPORTANCIA_ALTA <= 10`.

Ejemplo de corte más agresivo:

```python
IMPORTANCIA_MINIMA = 5
VOZ_PAUSA_MINIMA = 0.5
VOZ_MARGEN_ANTES = 0.5
VOZ_MARGEN_DESPUES = 0.25
```

Subir la exigencia puede quitar escenas buenas y frases útiles. Si se pierde contenido que quieres conservar, baja la puntuación mínima o aumenta los márgenes. Si casi todo parece interesante, el resultado puede seguir siendo largo.

## Velocidad y opciones anteriores

El modo principal usa Whisper y el modelo local `qwen3:8b`. Al repetir un vídeo puede reutilizar la transcripción y las puntuaciones compatibles; cambiar umbrales o márgenes recalcula los cortes. La primera ejecución tarda más y la exportación también puede durar bastante. Para un vídeo de cuatro horas, prueba antes con un fragmento corto. No se ha comprobado todavía el proceso completo con cuatro horas reales.

Se conservan los accesos anteriores para quien quiera comparar: **Iniciar solo voz.bat** elimina pausas detectadas, pero no valora si una conversación es rutinaria; **Iniciar voz e importancia.bat** usa el mismo proceso principal. Para el canal, empieza por **Iniciar editor.bat**. Ambos accesos alternativos también sobrescriben `output/final_video.mp4`.

El botón **Iniciar solo voz.bat** usa sus propios márgenes: `SOLO_VOZ_MARGEN_ANTES = 2.0` y `SOLO_VOZ_MARGEN_DESPUES = 1.0`. Puedes cambiarlos en `config.py` sin alterar los márgenes del editor principal. Las pausas más cortas que los márgenes combinados pueden permanecer completas al unirse los fragmentos.
