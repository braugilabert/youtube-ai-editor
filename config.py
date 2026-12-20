# ==========================================
# CONFIGURACION GENERAL
# ==========================================

# Video de entrada
VIDEO_FILE = "input/video.mp4"

# Whisper
WHISPER_MODEL = "large-v3"

# Ollama
OLLAMA_MODEL = "qwen3:8b"
OLLAMA_CONTEXT = 4096
OLLAMA_BATCH_SIZE = 4
# Desactivar el razonamiento adicional para acelerar el análisis.
# None usa el comportamiento predeterminado del modelo.
OLLAMA_THINK = False
OLLAMA_URL = "http://localhost:11434/api/generate"

# Fragmentacion
#
# Bloques cortos para permitir cortes más precisos.
#
CHUNK_SECONDS = 20

# Separar bloques cuando no hay voz transcrita durante este intervalo.
MAX_TRANSCRIPT_GAP = 10

# "cpu" o "cuda" (CUDA requiere una instalación compatible).
WHISPER_DEVICE = "cuda"

# Exportación de vídeo: "gpu" usa NVIDIA NVENC; "cpu" usa libx264.
EXPORTACION_VIDEO = "gpu"
# Calidad NVENC de 0 a 51: un número menor conserva más detalle y ocupa más.
NVENC_CALIDAD = 18
# Velocidad de NVENC: p2 es más rápido; p4 ofrece otro equilibrio de compresión.
NVENC_PRESET = "p2"
# Exporta de 1 a 6 fragmentos a la vez; 4 es el valor predeterminado.
EXPORTACIONES_SIMULTANEAS = 4

# Modo predeterminado: "ia", "voz" o "importancia".
MODO_EDICION = "importancia"
# Detección de voz: ajustes generales utilizados por el editor principal.
VOZ_PAUSA_MINIMA = 0.8
VOZ_MARGEN_ANTES = 0.5
VOZ_MARGEN_DESPUES = 0.5
VOZ_SENSIBILIDAD = 0.5

# Márgenes específicos del botón «Iniciar solo voz.bat».
SOLO_VOZ_MARGEN_ANTES = 2.0
SOLO_VOZ_MARGEN_DESPUES = 1.0

# Conservar voz con nota 5 o más; en los momentos importantes, añadir contexto.
IMPORTANCIA_MINIMA = 5
IMPORTANCIA_ALTA = 7
IMPORTANCIA_CONTEXTO_ANTES = 1.0
IMPORTANCIA_CONTEXTO_DESPUES = 0.5

# El modelo debe puntuar al menos esto
# para que el segmento se conserve.

MIN_SCORE = 6

# Segundos de contexto conservados antes y después de cada bloque seleccionado.
PRE_ROLL_SECONDS = 2
POST_ROLL_SECONDS = 1

# Objetivo final aproximado
TARGET_DURATION_MINUTES = 45

# Deteccion de silencios
MIN_SILENCE_DURATION = 2
MIN_SILENCE_DB = -35

# Archivos generados

TRANSCRIPT_FILE = "transcripts/transcript.json"

CHUNKS_FILE = "analysis/chunks.json"

DECISIONS_FILE = "analysis/decisions.json"

SEGMENTS_FILE = "analysis/segments.json"

OUTPUT_VIDEO = "output/final_video.mp4"

# Crea propuestas para YouTube después de exportar. En solo voz requiere
# transcripción y Ollama; cambia a False para mantener ese modo más rápido.
METADATOS_YOUTUBE = True
