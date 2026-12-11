import json
import os
import sys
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
    """Discard timestamps outside the actual video stream and clip the tail."""
    with av.open(VIDEO_FILE) as container:
        video = next((stream for stream in container.streams if stream.type == 'video'), None)
        if video and video.duration is not None:
            duration = float(video.duration * video.time_base)
        elif container.duration is not None:
            duration = container.duration / av.time_base
        else:
            raise ValueError('No se pudo determinar la duración del vídeo.')
    result = []
    for segment in transcript:
        if segment['start'] >= duration:
            continue
        segment = dict(segment)
        segment['end'] = min(segment['end'], duration)
        if segment['end'] > segment['start']:
            result.append(segment)
    if len(result) != len(transcript) or any(a['end'] != b['end'] for a, b in zip(result, transcript)):
        print('[AVISO] Se han limitado los tiempos de la transcripción al final real del vídeo.')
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
