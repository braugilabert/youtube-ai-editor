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

El modo principal usa Whisper y el modelo local `qwen3:8b`. Al repetir un vídeo puede reutilizar la transcripción y las puntuaciones compatibles; cambiar umbrales o márgenes recalcula los cortes. La primera ejecución tarda más y la exportación también puede durar bastante. Se completó una prueba de unas cuatro horas en modo solo voz con la configuración anterior de exportación por CPU. Los tiempos dependen del vídeo y todavía no se ha medido una ejecución completa con GPU, P2 y dos fragmentos simultáneos.

La exportación de todos los botones utiliza por defecto la GPU NVIDIA mediante NVENC (`EXPORTACION_VIDEO = "gpu"` en `config.py`). Usa H.264 con calidad variable (`NVENC_CALIDAD = 20`): no fija los Mbps de YouTube y el tamaño depende del contenido. Una cifra de calidad menor suele conservar más detalle y producir archivos mayores. Revisa las escenas con mucho movimiento. Si la exportación da un error de NVENC o ejecutas el programa en un equipo sin una NVIDIA compatible, cambia `EXPORTACION_VIDEO = "cpu"` en `config.py` y vuelve a ejecutar; la CPU usa libx264. No se cambia automáticamente a CPU si hay un error.

El ajuste de velocidad es `NVENC_PRESET = "p2"`. Para volver al ajuste anterior, cambia ese valor a `"p4"`. En una prueba de codificación de 30 segundos, P2 tardó unos 2,5 segundos frente a 4,2 con P4; esa prueba no incluyó el proceso completo ni estableció diferencias de calidad o tamaño. La velocidad, el tamaño y la calidad pueden variar según el vídeo; compara escenas con mucho movimiento antes de sacar conclusiones.

Para acelerar la exportación, `EXPORTACIONES_SIMULTANEAS = 2` procesa hasta dos fragmentos a la vez y después los une en el orden original. La lectura del vídeo sigue usando la CPU. Si tu equipo va demasiado cargado o da problemas, cambia el valor a `1` para exportar uno a uno. En una muestra de ocho fragmentos se comparó la unión, el audio decodificado y una selección de fotogramas; no es una garantía sobre todos los vídeos. La ganancia depende del vídeo y del equipo; todavía no se ha medido en una grabación completa de cuatro horas.

Se conservan los accesos anteriores para quien quiera comparar: **Iniciar solo voz.bat** elimina pausas detectadas, pero no valora si una conversación es rutinaria; **Iniciar voz e importancia.bat** usa el mismo proceso principal. Para el canal, empieza por **Iniciar editor.bat**. Ambos accesos alternativos también sobrescriben `output/final_video.mp4`.

El botón **Iniciar solo voz.bat** usa sus propios márgenes: `SOLO_VOZ_MARGEN_ANTES = 2.0` y `SOLO_VOZ_MARGEN_DESPUES = 1.0`. Puedes cambiarlos en `config.py` sin alterar los márgenes del editor principal. Las pausas más cortas que los márgenes combinados pueden permanecer completas al unirse los fragmentos.

## Calidad para YouTube

El vídeo largo de la prueba tenía 1920 × 1080, aproximadamente 60 fotogramas por segundo y una tasa media de vídeo de unos 2,7 Mbps. [YouTube recomienda aproximadamente 12 Mbps para subidas SDR a 1080p y 60 fps](https://support.google.com/youtube/answer/1722171?hl=es). Es una recomendación, no un mínimo obligatorio ni un límite máximo. El ajuste de calidad variable actual no garantiza esa cifra: depende del vídeo y del codificador.

Revisa especialmente las escenas con mucho movimiento y el tamaño de las nuevas exportaciones. YouTube volverá a procesar lo que subas. Aumentar el bitrate de un archivo ya comprimido no recupera los detalles que haya perdido: para comparar calidades, vuelve a exportar desde el original. Para vídeos de más de 15 minutos, consulta [los requisitos de YouTube para vídeos largos](https://support.google.com/youtube/answer/71673?hl=es).
