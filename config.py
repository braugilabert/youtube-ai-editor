# ==========================================
# CONFIGURACION GENERAL
# ==========================================

# Video de entrada
VIDEO_FILE = "input/video.mp4"

# Whisper
WHISPER_MODEL = "large-v3"

# Ollama
OLLAMA_MODEL = "qwen3:8b"
# Desactivar el razonamiento adicional para acelerar el análisis.
# None usa el comportamiento predeterminado del modelo.
OLLAMA_THINK = False
OLLAMA_URL = "http://localhost:11434/api/generate"

# Fragmentacion
#
# 120 segundos = 2 minutos
#
# Mucho mejor que los 5 minutos iniciales
#
CHUNK_SECONDS = 120

# Separar bloques cuando no hay voz transcrita durante este intervalo.
MAX_TRANSCRIPT_GAP = 10

# "cpu" o "cuda" (CUDA requiere una instalación compatible).
WHISPER_DEVICE = "cpu"

# El modelo debe puntuar al menos esto
# para que el segmento se conserve.

MIN_SCORE = 5

# Segundos de contexto conservados antes y después de cada bloque seleccionado.
PRE_ROLL_SECONDS = 15
POST_ROLL_SECONDS = 1

# Objetivo final aproximado
TARGET_DURATION_MINUTES = 50

# Deteccion de silencios
MIN_SILENCE_DURATION = 2
MIN_SILENCE_DB = -35

# Archivos generados

TRANSCRIPT_FILE = "transcripts/transcript.json"

CHUNKS_FILE = "analysis/chunks.json"

DECISIONS_FILE = "analysis/decisions.json"

SEGMENTS_FILE = "analysis/segments.json"

OUTPUT_VIDEO = "output/final_video.mp4"