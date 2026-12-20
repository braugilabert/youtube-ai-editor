# Lee esto antes de empezar

## ¿Qué botón elijo?

### Iniciar solo voz.bat — el más rápido

Quita pausas donde no detecta voz. Con la configuración actual conserva **2 segundos antes y 1 segundo después** de cada intervención detectada. Para elegir los cortes no transcribe ni decide si una conversación o jugada es interesante. Puede detectar también voces del juego u otras personas. Después de exportar, transcribe para preparar las propuestas de YouTube; esta etapa añade tiempo y se puede desactivar con `METADATOS_YOUTUBE = False` en `config.py`.

### Iniciar editor.bat — opción principal para el canal

Con la configuración actual combina detección de voz y análisis de la transcripción con IA: intenta quitar pausas largas y partes de poco interés, y conserva más contexto en momentos destacados. Tarda más porque usa Whisper y Qwen. La IA no ve las imágenes y puede equivocarse; revisa el resultado. Si cambias `MODO_EDICION` en `config.py`, este botón seguirá el modo que hayas seleccionado.

## Para procesar tu vídeo

1. Copia el vídeo a `input` y llama a la copia `video.mp4`. Guarda el original en otro lugar.
2. Elige **un solo botón** y deja la ventana abierta hasta que termine. La ventana indica qué modo está usando.
3. Encuentra el resultado en `output/final_video.mp4` y revísalo. En `output/final_video.youtube.md` encontrarás propuestas de títulos, descripción, capítulos, hashtags y palabras clave. Revisa y edita el texto y las marcas antes de usarlos. Cada ejecución puede sobrescribir ambos archivos: guarda una copia antes de ejecutar otra.

Si aparece un aviso de que fallaron las propuestas, el vídeo exportado sigue disponible; un archivo de propuestas antiguo puede pertenecer a otra ejecución. La IA usa muestras de la voz conservada y no ve las imágenes. Los capítulos son aproximados y deben revisarse.

Para repetir solo las propuestas sin volver a crear el vídeo, usa **Regenerar propuestas YouTube.bat**. Conserva el vídeo original, el montaje y los cortes tal como estaban al exportar: el botón comprueba que correspondan entre sí. Para montajes creados antes de esta mejora, tendrás que ejecutar el editor completo una vez para que guarde esa comprobación.

Para un vídeo de cuatro horas, conecta el portátil a la corriente, evita la suspensión y asegúrate de tener bastante espacio para los fragmentos temporales y el vídeo final. El tiempo depende de los cortes y del equipo; el modo con IA suele tardar más. No ejecutes dos botones a la vez sobre el mismo vídeo porque comparten archivos de progreso y salida.

En una prueba real de aproximadamente cuatro horas, el modo solo voz seleccionó unas 2 horas y 22 minutos y tardó alrededor de 1 hora y 1 minuto en total. Aquella exportación usó la configuración anterior de CPU y un fragmento a la vez: las optimizaciones posteriores de GPU y varios fragmentos simultáneos se han comprobado en muestras cortas, pero no todavía en una grabación larga completa. No se puede garantizar el tiempo de otro vídeo.

Ambos botones exportan con la GPU NVIDIA, ajuste NVENC `p2` y hasta cuatro fragmentos a la vez; el vídeo se lee con la CPU. El ajuste prioriza la velocidad: revisa la calidad y el tamaño del próximo resultado. Puedes volver a `p4`, a un solo fragmento o a la exportación con CPU desde `config.py`; también puedes probar hasta seis fragmentos a la vez. La guía de cortes explica cómo.

La carpeta `.venv` guarda las herramientas del editor en tu ordenador. No necesitas abrirla ni activarla: los botones la usan automáticamente. No la borres; está excluida del repositorio mediante `.gitignore`.

Para ajustar cuánto recorta y los márgenes, abre `GUIA_DE_CORTES.md`.
