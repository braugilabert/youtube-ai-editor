import json
import os
import sys
import math
import av
from tqdm import tqdm

from modules.checkpoint import digest, read_json, write_json

from config import (
    VIDEO_FILE,
    TRANSCRIPT_FILE,
    WHISPER_MODEL,
    WHISPER_DEVICE
)


def configure_cuda_libraries():
    """Make the NVIDIA libraries installed in this virtual environment available."""
    if os.name != 'nt' or WHISPER_DEVICE != 'cuda':
        return []
    site_packages = os.path.join(sys.prefix, 'Lib', 'site-packages', 'nvidia')
    paths = [os.path.join(site_packages, name, 'bin') for name in ('cublas', 'cudnn', 'cuda_nvrtc')]
    paths = [path for path in paths if os.path.isdir(path)]
    os.environ['PATH'] = os.pathsep.join(paths + [os.environ.get('PATH', '')])
    return [os.add_dll_directory(path) for path in paths]


def validate_video():

    if not os.path.exists(VIDEO_FILE):

        raise FileNotFoundError(
            f"No existe el vídeo: {VIDEO_FILE}"
        )


def video_identity():
    stat = os.stat(VIDEO_FILE)
    return {"path": os.path.realpath(VIDEO_FILE), "size": stat.st_size,
            "mtime_ns": stat.st_mtime_ns, "model": WHISPER_MODEL,
            "transcription_options": {"beam_size": 5, "vad_filter": True},
            "version": 1}


def limit_transcript_to_video(transcript):
    """Valida los tiempos y solo corrige pequeños excesos de redondeo al final."""
    with av.open(VIDEO_FILE) as container:
        video = next((stream for stream in container.streams if stream.type == 'video'), None)
        if video and video.duration is not None:
            duration = float(video.duration * video.time_base)
        elif container.duration is not None:
            duration = container.duration / av.time_base
        else:
            raise ValueError('No se pudo determinar la duración del vídeo.')
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError('La duración del vídeo no es válida.')
    result = []
    adjusted = 0
    previous_start = None
    tolerance = 1.0  # Some decoders can report a small overhang at the video end.
    for index, segment in enumerate(transcript, start=1):
        start = end = None
        try:
            start, end = segment['start'], segment['end']
            if (isinstance(start, bool) or isinstance(end, bool)
                    or not isinstance(start, (int, float)) or not isinstance(end, (int, float))
                    or not math.isfinite(start) or not math.isfinite(end) or end <= start):
                raise ValueError('inicio o fin inválido')
            if start < -0.05:
                raise ValueError('inicio negativo')
            if previous_start is not None and start < previous_start - 0.02:
                raise ValueError('fragmentos fuera de orden')
            if start > duration + tolerance or end > duration + tolerance:
                raise ValueError('marca de tiempo muy posterior al final del vídeo')
        except (KeyError, TypeError, ValueError) as error:
            def label(value):
                if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
                    return f'{value:.2f}'
                return 'no válido'
            raise ValueError(
                f'Tiempos de transcripción sospechosos en el fragmento {index}: {error}. '
                f'Inicio {label(start)} s, fin {label(end)} s; vídeo {duration:.2f} s. '
                'Se ha detenido el proceso para evitar cortes incorrectos; revisa la transcripción '
                'y la duración del vídeo antes de reintentar.'
            ) from error
        previous_start = start
        if start >= duration:
            adjusted += 1
            continue
        segment = dict(segment)
        segment['start'] = max(0, start)
        segment['end'] = min(end, duration)
        if segment['start'] != start or segment['end'] != end:
            adjusted += 1
        if segment['end'] > segment['start']:
            result.append(segment)
    if adjusted:
        print(f'[AVISO] Se han ajustado {adjusted} fragmentos con pequeñas diferencias en los límites del vídeo.')
    return result


def transcribe_video(restart=False):

    validate_video()

    print()
    print("=" * 50)
    print("TRANSCRIPCION")
    print("=" * 50)
    print()

    metadata_path = TRANSCRIPT_FILE + ".meta.json"
    identity = video_identity()
    transcript = read_json(TRANSCRIPT_FILE)
    metadata = read_json(metadata_path)
    if not restart and isinstance(transcript, list) and metadata == {
        "identity": identity, "transcript_hash": digest(transcript)
    }:
        print("[INFO] Reutilizando transcripción del mismo vídeo y modelo.")
        limited = limit_transcript_to_video(transcript)
        if limited != transcript:
            write_json(TRANSCRIPT_FILE, limited)
            write_json(metadata_path, {'identity': identity, 'transcript_hash': digest(limited)})
        return limited

    dll_handles = configure_cuda_libraries()
    from faster_whisper import WhisperModel
    print("[INFO] Cargando Whisper...")

    model = WhisperModel(
        WHISPER_MODEL,
        device=WHISPER_DEVICE,
        compute_type="auto"
    )

    print("[INFO] Iniciando transcripción...")

    segments, info = model.transcribe(
        VIDEO_FILE,
        beam_size=5,
        vad_filter=True
    )

    transcript = []

    count = 0

    duration = max(0, float(info.duration or 0))
    print('[INFO] El porcentaje indica la posición aproximada en el vídeo; puede avanzar a saltos.')
    progress = tqdm(total=duration or None, unit='s', desc='Transcripción',
                    bar_format='{desc}: {percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt} s [{elapsed}<{remaining}]' if duration else None)
    try:
      for segment in segments:

        count += 1

        transcript.append(
            {
                "start": round(
                    segment.start,
                    2
                ),

                "end": round(
                    segment.end,
                    2
                ),

                "text": segment.text.strip()
            }
        )

        if duration:
            progress.update(max(0, min(duration, segment.end) - progress.n))
      if duration:
          progress.update(max(0, duration - progress.n))
    finally:
      progress.close()

    transcript = limit_transcript_to_video(transcript)
    write_json(TRANSCRIPT_FILE, transcript)
    write_json(metadata_path, {"identity": identity, "transcript_hash": digest(transcript)})

    print()
    print(
        f"[OK] Transcripción guardada en:"
    )
    print(
        f"     {TRANSCRIPT_FILE}"
    )
    print()

    print(
        f"[INFO] Total segmentos: {len(transcript)}"
    )

    return transcript
