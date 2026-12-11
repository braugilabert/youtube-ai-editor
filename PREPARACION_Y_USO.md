# Preparación y uso de YouTube AI Editor

## Preparación realizada

- Instalación de Python 3.12 y creación del entorno local `.venv`.
- Instalación de las dependencias del editor y de FFmpeg dentro del entorno.
- Descargas iniciadas: `qwen3:8b` para Ollama y `large-v3` para Whisper. La descarga de Whisper ha sufrido tiempos de espera y puede necesitar reintentarse al iniciar el editor.
- Creación del acceso `Iniciar editor.bat` y ejecución de las pruebas del proyecto.

## Cómo usarlo

1. Copia un vídeo con voz a la carpeta `input` y llama a la copia `video.mp4`. Conserva el original en otro lugar.
2. Comprueba que Ollama está abierto.
3. Haz doble clic en `Iniciar editor.bat`. Se abrirá una ventana con el progreso. Déjala abierta hasta que termine.
4. Encontrarás el resultado en `output/final_video.mp4`. Revísalo antes de publicarlo: la IA se basa en lo que se dice y no ve las imágenes.

La primera prueba puede tardar bastante: Whisper está configurado en CPU con el modelo grande. El archivo final se sobrescribe en cada ejecución: guarda una copia si quieres conservarlo. Si se interrumpe el análisis, vuelve a iniciar el editor; reutilizará el progreso compatible. Si aparece un error, guarda el texto que muestra la ventana para poder revisarlo.


## Progreso

La ventana muestra un porcentaje independiente para la transcripción, el análisis y la exportación de fragmentos. En la transcripción es una estimación basada en la posición del vídeo y puede avanzar a saltos o quedarse quieta mientras carga el modelo. Al terminar la exportación de fragmentos aún falta unirlos; espera al mensaje de vídeo generado.

## GPU NVIDIA

Whisper está configurado para usar la GPU NVIDIA mediante CUDA. Las bibliotecas necesarias están instaladas en `.venv`; se ha probado la transcripción en GPU con un modelo pequeño. El modelo principal sigue siendo `large-v3` y necesita terminar su descarga antes del primer uso. Ollama se ejecuta después de la transcripción. Si la GPU da problemas, puede cambiarse `WHISPER_DEVICE` a `cpu` en `config.py`.

## Ajustes de corte automático

El editor analiza ahora bloques de unos 20 segundos, con dos segundos de margen anterior y puntuación mínima 6. Une solo los cortes que se solapan o están separados como máximo medio segundo. La transcripción se limita a la duración real del vídeo. Estos ajustes buscan un montaje más corto, pero la duración y la calidad de los cortes dependen del contenido; revisa siempre el resultado. La prueba automática con `input/video.mp4` pasó de 67 a aproximadamente 32 segundos.
