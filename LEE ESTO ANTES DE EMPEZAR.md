# Lee esto antes de empezar

## ¿Qué botón elijo?

### Iniciar solo voz.bat — el más rápido

Quita pausas donde no detecta voz. Con la configuración actual conserva **2 segundos antes y 1 segundo después** de cada intervención detectada. No transcribe ni decide si una conversación o jugada es interesante. Puede detectar también voces del juego u otras personas. Úsalo si quieres recortar pausas rápidamente.

### Iniciar editor.bat — opción principal para el canal

Con la configuración actual combina detección de voz y análisis de la transcripción con IA: intenta quitar pausas largas y partes de poco interés, y conserva más contexto en momentos destacados. Tarda más porque usa Whisper y Qwen. La IA no ve las imágenes y puede equivocarse; revisa el resultado. Si cambias `MODO_EDICION` en `config.py`, este botón seguirá el modo que hayas seleccionado.

### Iniciar voz e importancia.bat — igual que el principal ahora

Ejecuta directamente el modo de voz y valoración con IA. **Con los ajustes actuales hace lo mismo que Iniciar editor.bat**. Este botón conserva ese modo aunque cambies `MODO_EDICION`.

## Para procesar tu vídeo

1. Copia el vídeo a `input` y llama a la copia `video.mp4`. Guarda el original en otro lugar.
2. Elige **un solo botón** y deja la ventana abierta hasta que termine. La ventana indica qué modo está usando.
3. Encuentra el resultado en `output/final_video.mp4` y revísalo. Cada ejecución sobrescribe ese archivo: guarda una copia antes de ejecutar otra.

Para un vídeo de cuatro horas, conecta el portátil a la corriente, evita la suspensión y asegúrate de tener bastante espacio para los fragmentos temporales y el vídeo final. El tiempo depende de los cortes y del equipo; el modo con IA suele tardar más. No ejecutes dos botones a la vez sobre el mismo vídeo porque comparten archivos de progreso y salida.

En una prueba real de aproximadamente cuatro horas, el modo solo voz seleccionó unas 2 horas y 22 minutos y tardó alrededor de 1 hora y 1 minuto en total. Aquella exportación usó la configuración anterior de CPU y un fragmento a la vez: las optimizaciones posteriores de GPU y dos fragmentos simultáneos se han comprobado en muestras cortas, pero no todavía en una grabación larga completa. No se puede garantizar el tiempo de otro vídeo.

Ambos botones exportan con la GPU NVIDIA, ajuste NVENC `p2` y hasta dos fragmentos a la vez; el vídeo se lee con la CPU. El ajuste prioriza la velocidad: revisa la calidad y el tamaño del próximo resultado. Puedes volver a `p4`, a un solo fragmento o a la exportación con CPU desde `config.py`; la guía de cortes explica cómo.

La carpeta `.venv` guarda las herramientas del editor en tu ordenador. No necesitas abrirla ni activarla: los botones la usan automáticamente. No la borres; está excluida del repositorio mediante `.gitignore`.

Para ajustar cuánto recorta y los márgenes, abre `GUIA_DE_CORTES.md`.
