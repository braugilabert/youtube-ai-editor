# V3: preparación para YouTube

La V3 genera propuestas locales y editables junto al vídeo, sin publicar ni conectar ninguna cuenta.

## Funciones implementadas

- `output/final_video.youtube.md`: hasta tres títulos, descripción corta con espacio para enlaces, capítulos, hashtags y palabras clave. Revisa y modifica el texto antes de usarlo.
- `output/final_video.timeline.json`: mapa de los fragmentos conservados y sus posiciones aproximadas en el montaje.
- `output/final_video.transcript.json`: transcripción asociada al montaje. Una frase que cruza un corte se marca como `partial` y conserva el texto completo, aunque alguna palabra se haya eliminado.
- Los capítulos aparecen en «Momentos» listos para copiar a la descripción de YouTube, con `0:00 Inicio` y horas desde `1:00:00`. En cada parte del montaje la IA elige una frase real de la transcripción y la aplicación coloca la marca en el inicio de esa frase en el montaje; se priorizan frases completas y se mantienen al menos 10 segundos por capítulo. El nombre propuesto solo se acepta si aparece literalmente en la frase; en caso contrario se usa la frase, por lo que algunos nombres pueden resultar poco naturales. La IA no ve el vídeo, puede escoger una frase poco representativa y no detecta todos los cambios de tema; comprueba el contenido y los tiempos antes de publicar. Si el vídeo dura menos de 30 segundos se avisa de que no puede cumplir los tres capítulos de al menos 10 segundos que exige YouTube.
- Las propuestas se generan después del renderizado y no modifican las decisiones de corte. Si fallan, se avisa y el vídeo exportado permanece disponible. Un archivo de propuestas antiguo puede corresponder a otra ejecución.
- `Regenerar propuestas YouTube.bat` repite las propuestas sin renderizar. La exportación registra la identidad del original, la del montaje y una huella de los cortes; si han cambiado o el montaje es anterior a esta función, se pide ejecutar de nuevo el editor completo. La identidad de los vídeos usa ruta, tamaño y fecha. Si un lote de capítulos es inválido, se reintentan sus capítulos por separado.
- `METADATOS_YOUTUBE = False` en `config.py` desactiva estas propuestas. En modo solo voz, dejarlas activas añade una transcripción y llamadas a Ollama después de exportar. `--sin-render` no genera propuestas para un vídeo anterior.

## Limitaciones y evaluación

La selección de extractos para la IA es una muestra repartida por el montaje, no la transcripción completa. Los tiempos se calculan con las duraciones de concatenación y pueden variar ligeramente por fotogramas o audio. Conviene comparar las propuestas con el vídeo terminado en grabaciones reales y ajustar los textos manualmente.

La subida automática, la conexión con una cuenta de YouTube y la publicación no forman parte de esta versión.
