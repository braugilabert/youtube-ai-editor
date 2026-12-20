# Preparación y uso de YouTube AI Editor

Este archivo resume la preparación realizada en este equipo. Para elegir botón y empezar, consulta [Lee esto antes de empezar](LEE%20ESTO%20ANTES%20DE%20EMPEZAR.md). Para ajustar los cortes, consulta [la guía de cortes](GUIA_DE_CORTES.md).

## Preparación realizada

- Se instaló Python 3.12 y se creó el entorno local `.venv`, con las dependencias del editor y FFmpeg. Los botones utilizan ese entorno automáticamente; no hace falta activarlo a mano. La carpeta se conserva en el ordenador y Git la ignora.
- Se descargaron `qwen3:8b` para Ollama y `large-v3` para Whisper. Whisper está configurado para usar CUDA en la GPU NVIDIA; se comprobó la transcripción con el modelo grande en un vídeo corto.
- Se prepararon los botones `Iniciar editor.bat` e `Iniciar solo voz.bat`. El acceso duplicado de voz e importancia se integró en el botón principal. La guía inicial explica sus diferencias y qué archivo produce cada uno.
- La exportación usa por defecto NVIDIA NVENC para codificar H.264, calidad variable `20`, preset rápido `p2` y hasta cuatro fragmentos simultáneos. La CPU sigue leyendo el vídeo; el audio se codifica en AAC. Se puede volver a la CPU, al preset `p4` o a un solo fragmento desde `config.py`. También se puede probar hasta 6 con `EXPORTACIONES_SIMULTANEAS`; aumentar el valor puede cargar más el equipo.

## Cómo usarlo

1. Copia un vídeo con voz a la carpeta `input` y llama a la copia `video.mp4`. Conserva el original en otro lugar.
2. Comprueba que Ollama está abierto. El botón solo voz no utiliza Whisper ni Ollama para elegir cortes, pero sí para generar las propuestas de YouTube después de exportar. Para omitir esas propuestas, cambia `METADATOS_YOUTUBE` a `False` en `config.py`.
3. Haz doble clic en el botón elegido. Se abrirá una ventana con el modo y el progreso. Déjala abierta hasta que termine.
4. Encontrarás el resultado en `output/final_video.mp4`. Las siguientes ejecuciones sobrescriben ese archivo: renómbralo o cópialo antes si quieres conservarlo. La IA no ve las imágenes y puede equivocarse; revisa el resultado.

No ejecutes dos botones al mismo tiempo, porque comparten archivos temporales y de salida. Si se interrumpe el análisis de IA, al volver a ejecutarlo se reutilizarán la transcripción y las decisiones compatibles; la exportación vuelve a empezar. La transcripción solo se guarda al completarse. Tras un error o una ejecución sin exportar podría seguir existiendo un resultado antiguo: comprueba la fecha y los mensajes antes de tomarlo como resultado nuevo.

## Progreso

La ventana muestra progreso por fase. La transcripción puede avanzar a saltos o quedarse quieta mientras carga el modelo. En la exportación se muestran el avance y los fragmentos completados; al llegar al 100 % todavía falta unirlos. Espera al mensaje de vídeo generado. Si aparece un error, guarda el texto que muestra la ventana para poder revisarlo.

## Pruebas y tiempos observados

Una prueba real de aproximadamente cuatro horas en modo solo voz seleccionó unas 2 horas y 22 minutos y tardó alrededor de 1 hora y 1 minuto; se hizo antes de activar la exportación con GPU y varios fragmentos simultáneos. No se ha vuelto a medir un vídeo largo completo con esas optimizaciones ni con P2.

En una muestra de ocho fragmentos, la exportación GPU tardó aproximadamente 8,6 segundos uno a uno y 5,4 segundos de dos en dos. Se comprobaron duración, pistas, audio decodificado y fotogramas muestreados. En otra prueba corta de solo codificación, P2 fue más rápido que P4, pero no se compararon su calidad y tamaño en un vídeo completo. Estos tiempos no garantizan la duración de otros trabajos.

Los ajustes de calidad variable no fijan los Mbps. Revisa escenas con mucho movimiento y el tamaño del archivo; aumentar el bitrate de un archivo ya comprimido no recupera los detalles que haya perdido.
