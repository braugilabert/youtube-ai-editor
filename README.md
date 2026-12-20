# 🎬 YouTube AI Editor

Una herramienta local para convertir grabaciones largas en un primer montaje más corto para YouTube. La idea es quitar parte de lo que sobra —pausas largas, esperas, conversaciones rutinarias o fragmentos poco interesantes— y conservar lo que aporta a la historia.

**Ejemplo al iniciar el editor desde `Iniciar editor.bat`:**

![YouTube AI Editor ejecutándose desde el botón Iniciar editor.bat](assets/readme-preview.png)

**Es un primer corte automático, no un sustituto de la revisión humana.** La IA solo lee la transcripción: puede perder una escena importante sin voz, conservar una pausa dentro de un bloque o descartar algo que tenía sentido en el contexto. Revisa siempre el resultado antes de publicarlo y conserva el vídeo original.

## Cómo funciona

1. El modo principal detecta los tramos con voz; **Faster Whisper** los transcribe.
2. La transcripción se divide en bloques de aproximadamente 20 segundos; las pausas largas entre frases también separan bloques.
3. Un modelo local mediante **Ollama** puntúa cada bloque y decide si merece conservarse.
4. Se combinan los tramos de voz con las puntuaciones: se recortan pausas largas y los bloques considerados poco interesantes, y se añade más contexto a los destacados. Los márgenes solapados se unen.
5. **FFmpeg** recorta y une esos intervalos en un vídeo final.

El análisis de IA se hace localmente, sin API de pago. La primera descarga de modelos y dependencias sí necesita conexión a internet. Qwen no ve las imágenes ni escucha el audio directamente. El modo «solo voz» selecciona los cortes sin Whisper ni Ollama, pero por defecto los utiliza después del renderizado para preparar las propuestas de YouTube.

## Requisitos e instalación

- Python 3.10 o superior.
- FFmpeg disponible en la línea de comandos.
- Para la exportación con GPU configurada por defecto, GPU NVIDIA y controlador compatibles con NVENC. Si no está disponible, cambia `EXPORTACION_VIDEO` a `"cpu"` en `config.py`.
- [Ollama](https://ollama.com/) instalado y en ejecución.
- Espacio suficiente para el vídeo, los modelos y los archivos temporales. El tamaño y la velocidad dependen mucho del equipo y de los modelos elegidos.

Crea un entorno virtual e instala las dependencias:

```bash
python -m venv .venv
# macOS / Linux
source .venv/bin/activate
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Descarga el modelo de Ollama configurado por defecto y comprueba FFmpeg:

```bash
ollama pull qwen3:8b
ffmpeg -version
```

Primero se ejecuta Whisper y después Qwen analiza la transcripción; no se transcribe el vídeo dos veces. Faster Whisper descargará su modelo la primera vez que se use. El predeterminado es `large-v3`, que requiere recursos considerables; puedes elegir otro en `config.py`.

## Uso

Para empezar en Windows, consulta [Lee esto antes de empezar](LEE%20ESTO%20ANTES%20DE%20EMPEZAR.md). [La guía de cortes](GUIA_DE_CORTES.md) explica los botones, sus márgenes y cómo ajustar la intensidad. Con la configuración actual, `Iniciar editor.bat` combina voz y valoración con IA; `Iniciar solo voz.bat` elimina pausas detectadas y no valora el contenido.

1. Coloca el vídeo en `input/video.mp4`, o cambia `VIDEO_FILE` en `config.py`.
2. Asegúrate de que Ollama está funcionando y que el modelo elegido está descargado.
3. Ejecuta desde la raíz del proyecto:

```bash
python run.py
```

Encontrarás el montaje en `output/final_video.mp4`. Cada ejecución sobrescribe los archivos de salida con los mismos nombres. Si el análisis falla, el proceso se detiene. Al volver a ejecutar, reutiliza la transcripción y las decisiones guardadas cuando corresponden al mismo vídeo y configuración. La transcripción solo se guarda al completarse; si se interrumpe a mitad, hay que repetirla.

Al terminar, `output/final_video.youtube.md` contiene títulos, descripción corta, capítulos, hashtags y palabras clave editables. Se generan localmente con el mismo modelo de Ollama a partir de muestras de la transcripción conservada; revisa el contenido y las marcas antes de publicarlo. Los archivos `output/final_video.timeline.json` y `output/final_video.transcript.json` permiten consultar el mapa de cortes y la transcripción aproximada del montaje. Una frase parcialmente cortada conserva el texto completo y se marca con `partial`; no garantiza que todas sus palabras sigan en el vídeo. En «Momentos» encontrarás una lista para copiar en la descripción de YouTube, que comienza en `0:00 Inicio` y añade horas a partir de `1:00:00`. Para cada parte, la IA elige una frase de una muestra y el programa coloca la marca en el comienzo de esa frase en el montaje. El título se limita a texto literal de la frase para reducir nombres inventados, de modo que puede sonar poco natural. No detecta automáticamente todos los cambios de tema. Las marcas son aproximadas por los límites de transcripción, fotograma y audio. Para que YouTube reconozca capítulos hacen falta al menos tres marcas ordenadas y capítulos de 10 segundos como mínimo; en vídeos de menos de 30 segundos se mostrará un aviso.

La generación añade tiempo, especialmente en «solo voz», que ahora transcribe después de exportar. Para recuperar su funcionamiento rápido sin propuestas, pon `METADATOS_YOUTUBE = False` en `config.py`. Si falla la generación, se conserva el vídeo exportado y se muestra un aviso: un `.md` anterior puede ser de otra ejecución. Guarda una copia de las propuestas si quieres conservarlas, pues una ejecución posterior las sobrescribe. `--sin-render` no genera propuestas para evitar asociarlas a un vídeo anterior.

Para volver a crear las propuestas sin exportar de nuevo, abre `Regenerar propuestas YouTube.bat` o ejecuta `python run.py --solo-youtube`. Antes de transcribir o generar, el programa comprueba que el vídeo original, el montaje, los cortes y el modelo de Whisper coinciden con la exportación registrada. Una exportación anterior a esta función no tiene esa identificación: necesita una ejecución completa antes de poder usar el botón. Si cambiaste o sustituiste alguno de esos archivos, vuelve a ejecutar el editor. La comprobación de archivos usa ruta, tamaño y fecha, no una huella completa del vídeo. El botón funciona también con `METADATOS_YOUTUBE = False`, porque se ha solicitado expresamente la generación.

Si Ollama responde con un lote de capítulos incompleto o inválido, el editor reintenta cada capítulo por separado; si la conexión falla o una respuesta individual sigue siendo inválida, avisa sin reemplazar el Markdown anterior. Los lotes se limitan de tamaño para evitar aumentar innecesariamente el contexto de la IA y el uso de memoria.

### Grabaciones largas: reanudar y revisar

Cada grupo de bloques analizados se guarda en un archivo de progreso. Si se interrumpe el análisis, ejecuta de nuevo `python run.py`: continuará desde el último grupo guardado. La transcripción se reutiliza si coinciden la ruta, tamaño y fecha del vídeo, el modelo de Whisper y sus opciones; el análisis se reinicia si cambian los bloques, modelo de Ollama, instrucciones o ajustes de razonamiento. Cambiar los umbrales de selección o los márgenes reutiliza las decisiones compatibles y recalcula los cortes.

Para preparar los cortes sin exportar el vídeo, revisa `analysis/decisions.json` y `analysis/segments.json` después de ejecutar:

```bash
python run.py --sin-render
```

Para exportar después, ejecuta `python run.py`; reutilizará el trabajo compatible. Para repetir transcripción y análisis desde cero, usa `python run.py --reiniciar`. No ejecutes dos procesos sobre las mismas rutas simultáneamente. La comprobación de identidad del vídeo usa su ruta, tamaño y fecha, no una huella de todo el contenido; usa `--reiniciar` si has sustituido el archivo conservando esos datos. Un archivo final de una ejecución anterior puede seguir existiendo tras un fallo o después de `--sin-render`.

Se muestra el tiempo de cada etapa y una estimación durante el análisis. En el modo principal, un resumen compara selección de voz con márgenes, tiempo retirado, contexto añadido y duración final aproximada. Durante la exportación se usan las duraciones previstas para unir los fragmentos; el audio se guarda temporalmente sin comprimir y se codifica una vez al final, con progreso independiente. El espacio temporal y el tiempo de unión pueden aumentar. La duración seleccionada es aproximada; en el modo editorial `ia` puede incluir margen más allá del final del vídeo. La exportación todavía comienza de nuevo si se interrumpe.

Los archivos intermedios permiten revisar las decisiones:

| Archivo | Contenido |
| --- | --- |
| `transcripts/transcript.json` | Frases transcritas y tiempos. |
| `analysis/chunks.json` | Bloques enviados al modelo. |
| `analysis/decisions.json` | Puntuación, decisión y motivo de cada bloque. |
| `analysis/segments.json` | Intervalos seleccionados para el montaje. |
| `analysis/avisos_ia.log` | Historial de nuevos avisos técnicos de lotes, sin la transcripción. |
| `output/final_video.youtube-source.json` | Identificación del vídeo y de los cortes para regenerar propuestas de forma segura. |

## Configuración

Edita `config.py` antes de ejecutar:

- `EXPORTACION_VIDEO`: `"gpu"` usa el codificador H.264 NVENC de NVIDIA; `"cpu"` usa libx264. `NVENC_CALIDAD` controla la calidad variable de NVENC: valores menores normalmente dan más calidad y archivos más grandes. No establece un bitrate fijo. `NVENC_PRESET = "p2"` prioriza la velocidad; `"p4"` recupera el ajuste anterior.
- `EXPORTACIONES_SIMULTANEAS`: `4` exporta hasta cuatro fragmentos a la vez; admite valores enteros de `1` a `6`. Puedes probar `6` para reducir algo más el tiempo si tu equipo lo soporta; `1` reduce la carga. El resultado se une en el orden original.

- `VIDEO_FILE` y `OUTPUT_VIDEO`: rutas de entrada y salida.
- `WHISPER_MODEL`: modelo de transcripción.
- `WHISPER_DEVICE`: `cuda` por defecto para usar una GPU NVIDIA con un entorno CUDA compatible con Faster Whisper; `cpu` cambia la transcripción a CPU.
- `OLLAMA_MODEL` y `OLLAMA_URL`: modelo y dirección del servidor local. Por defecto se usa `qwen3:8b`.
- `METADATOS_YOUTUBE`: `True` genera las propuestas después de exportar; `False` desactiva esta etapa en todos los modos.
- `OLLAMA_THINK`: `False` desactiva el razonamiento adicional en modelos compatibles para agilizar el análisis; `True` lo activa y `None` usa el valor por defecto del modelo. El resultado editorial puede variar.
- `CHUNK_SECONDS`: duración aproximada a partir de la cual se cierra un bloque; una frase larga puede hacer que se supere.
- `MAX_TRANSCRIPT_GAP`: separación en segundos entre frases a partir de la cual se inicia otro bloque. Los intervalos largos sin voz entre bloques quedan fuera del montaje; aumentarlo puede conservar más contexto, pero también más esperas.
- `MIN_SCORE`: puntuación mínima de 0 a 10 del modo editorial `ia`. El modo principal `importancia` usa en cambio `IMPORTANCIA_MINIMA` e `IMPORTANCIA_ALTA`, descritos en la guía de cortes.
- `PRE_ROLL_SECONDS`: segundos que se recuperan antes de cada bloque seleccionado, aunque no haya voz. Sirve para incluir parte de la acción previa al comentario. El inicio nunca será anterior al segundo 0.
- `POST_ROLL_SECONDS`: segundos añadidos después de cada bloque seleccionado. Si el margen sobrepasa el final del vídeo, FFmpeg terminará al llegar al final.

### Ejemplos de configuración del modo editorial `ia`

Cambia estos valores en `config.py` según el vídeo. Son puntos de partida: la IA puede puntuar de forma distinta y también tiene que marcar el bloque como conservable.

| Estilo | `MIN_SCORE` | `PRE_ROLL_SECONDS` | `POST_ROLL_SECONDS` | Efecto esperado |
| --- | ---: | ---: | ---: | --- |
| Conservar bastante | 4 | 20 | 2 | Incluye más momentos medianamente interesantes y contexto. |
| Equilibrado (por defecto) | 6 | 2 | 1 | Aplica un margen corto y favorece cortes entre bloques. |
| Solo lo más destacado | 8 | 10 | 1 | Reduce más, con mayor riesgo de perder contexto. |

Por ejemplo, si tu comentario empieza en el segundo 100 y ese bloque se conserva, con `PRE_ROLL_SECONDS = 15` el corte empezará en el segundo 85. Si la acción ocurrió antes, aumenta ese margen. El margen se aplica a **todos los bloques seleccionados**: también puede recuperar parte de otro bloque descartado o de una espera. El modelo no sabe exactamente cuándo sucedió la acción ni puede garantizar que el comentario se refiera a ella.

`TARGET_DURATION_MINUTES`, `MIN_SILENCE_DURATION` y `MIN_SILENCE_DB` están reservados para mejoras futuras y **actualmente no modifican el resultado**. Los modos `voz` e `importancia` utilizan detección de voz; sus parámetros se explican en la guía de cortes.

## Limitaciones y mejoras pendientes

- La duración final no está garantizada: depende de los bloques elegidos por el modelo.
- Los cortes pueden comenzar o terminar de forma brusca. Los modos `voz` e `importancia` usan detección de voz para eliminar pausas; el modo editorial `ia` selecciona bloques completos. No hay detección precisa de repeticiones.
- El contenido sin voz que quede fuera de los márgenes, incluido el principio y el final anteriores o posteriores a la transcripción, puede quedar fuera. Un vídeo sin voz transcrita no se puede procesar con este flujo.
- El contexto entre bloques es limitado; el modelo puede interpretar mal una explicación, una broma o un momento relevante.
- Todavía no hay previsualización, revisión interactiva, reanudación de la exportación ni análisis visual. Los capítulos son propuestas que requieren revisión. La transcripción completada y el análisis compatible sí se pueden reutilizar.
- Los fragmentos temporales de FFmpeg se eliminan al terminar la exportación o si falla.

Las siguientes mejoras útiles serían cortes por frase, revisión manual antes del renderizado, reanudación de la exportación y una selección orientada a una duración aproximada. El estado de los metadatos está en [ROADMAP_V3.md](ROADMAP_V3.md).

## Pruebas

Las pruebas simulan las respuestas de Ollama y no requieren modelos ni vídeos del usuario. Una prueba de integración genera un vídeo sintético y necesita FFmpeg con el codificador libx264; se omite si no se encuentra FFmpeg. Instala primero las dependencias y ejecuta:

```bash
python -m unittest discover -s tests -v
```
