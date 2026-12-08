import json
import os

from modules.checkpoint import digest, read_json, write_json

from config import (
    VIDEO_FILE,
    TRANSCRIPT_FILE,
    WHISPER_MODEL,
    WHISPER_DEVICE
)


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
        return transcript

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

        if count % 100 == 0:

            print(
                f"[INFO] {count} segmentos procesados..."
            )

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