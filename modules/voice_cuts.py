"""Detecta voz por ventanas para no cargar grabaciones largas enteras en memoria."""
import subprocess
import tempfile

import av
import numpy as np
from tqdm import tqdm
from faster_whisper.vad import VadOptions, get_speech_timestamps

from config import (VIDEO_FILE, SEGMENTS_FILE, VOZ_PAUSA_MINIMA,
                    VOZ_MARGEN_ANTES, VOZ_MARGEN_DESPUES, VOZ_SENSIBILIDAD)
from modules.checkpoint import write_json


def detect_voice(margen_antes=None, margen_despues=None):
    if margen_antes is None:
        margen_antes = VOZ_MARGEN_ANTES
    if margen_despues is None:
        margen_despues = VOZ_MARGEN_DESPUES
    if (VOZ_PAUSA_MINIMA <= 0 or margen_antes < 0 or margen_despues < 0
            or not 0 < VOZ_SENSIBILIDAD < 1):
        raise ValueError('Revisa los ajustes de voz en config.py.')
    with av.open(VIDEO_FILE) as container:
        stream = next((s for s in container.streams if s.type == 'video'), None)
        if stream is None or stream.duration is None:
            raise ValueError('No se pudo determinar la duración del vídeo.')
        duration = float(stream.duration * stream.time_base)
    options = VadOptions(threshold=VOZ_SENSIBILIDAD,
                         min_silence_duration_ms=round(VOZ_PAUSA_MINIMA * 1000),
                         speech_pad_ms=0)
    rate = 16000
    window_bytes = rate * 2 * 60
    segments = []
    offset = 0
    command = ['ffmpeg', '-v', 'error', '-i', VIDEO_FILE, '-vn', '-ac', '1',
               '-ar', str(rate), '-f', 's16le', 'pipe:1']
    with tempfile.TemporaryFile(mode='w+', encoding='utf-8', errors='replace') as errors:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=errors)
        try:
            with tqdm(total=duration, unit='s', desc='Detección de voz') as progress:
                while True:
                    # BufferedReader.read(n) waits for n bytes unless EOF is reached.
                    raw = process.stdout.read(window_bytes)
                    if not raw:
                        break
                    audio = np.frombuffer(raw, dtype='<i2').astype(np.float32) / 32768.0
                    for part in get_speech_timestamps(audio, vad_options=options, sampling_rate=rate):
                        start = max(0, (offset + part['start']) / rate - margen_antes)
                        end = min(duration, (offset + part['end']) / rate + margen_despues)
                        if end <= start:
                            continue
                        if segments and start <= segments[-1]['end'] + 0.05:
                            segments[-1]['end'] = max(end, segments[-1]['end'])
                        else:
                            segments.append({'start': start, 'end': end})
                    offset += len(audio)
                    progress.update(max(0, min(duration, offset / rate) - progress.n))
            status = process.wait()
        finally:
            process.stdout.close()
            if process.poll() is None:
                process.kill()
                process.wait()
        if status:
            errors.seek(0)
            raise RuntimeError('No se pudo leer el audio: ' + errors.read())
    if not segments:
        raise ValueError('No se detectó voz. Comprueba el audio o ajusta VOZ_SENSIBILIDAD.')
    write_json(SEGMENTS_FILE, segments)
    print(f'[INFO] Fragmentos iniciales con voz y margen: {len(segments)}')
    return segments
