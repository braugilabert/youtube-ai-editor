import json
import os
import shutil
import subprocess
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from tqdm import tqdm

from config import (
    VIDEO_FILE,
    SEGMENTS_FILE,
    OUTPUT_VIDEO,
    EXPORTACION_VIDEO,
    NVENC_CALIDAD,
    NVENC_PRESET,
    EXPORTACIONES_SIMULTANEAS
)

TEMP_DIR = "output/temp_segments"


def video_encoder_args():
    if EXPORTACION_VIDEO == 'gpu':
        if not isinstance(NVENC_CALIDAD, (int, float)) or isinstance(NVENC_CALIDAD, bool) or not 0 <= NVENC_CALIDAD <= 51:
            raise ValueError('NVENC_CALIDAD debe estar entre 0 y 51.')
        if NVENC_PRESET not in ('p1', 'p2', 'p3', 'p4', 'p5', 'p6', 'p7'):
            raise ValueError('NVENC_PRESET debe estar entre "p1" y "p7".')
        return ['-c:v', 'h264_nvenc', '-preset', NVENC_PRESET, '-rc', 'vbr',
                '-cq', str(NVENC_CALIDAD), '-b:v', '0']
    if EXPORTACION_VIDEO == 'cpu':
        return ['-c:v', 'libx264', '-preset', 'fast', '-crf', '23']
    raise ValueError('EXPORTACION_VIDEO debe ser "gpu" o "cpu" en config.py.')


def run_command(command):

    result = subprocess.run(
        command,
        capture_output=True,
        text=True
    )

    if result.returncode != 0:

        print(result.stderr)

        raise RuntimeError(
            "FFmpeg devolvió un error"
        )

    return result


def create_temp_dir():

    if os.path.exists(TEMP_DIR):

        shutil.rmtree(
            TEMP_DIR
        )

    os.makedirs(
        TEMP_DIR,
        exist_ok=True
    )


def validate_segments():

    if not os.path.exists(
        SEGMENTS_FILE
    ):
        raise FileNotFoundError(
            SEGMENTS_FILE
        )

    with open(
        SEGMENTS_FILE,
        "r",
        encoding="utf-8"
    ) as file:

        segments = json.load(
            file
        )

    if len(segments) == 0:

        raise ValueError(
            "No hay segmentos para exportar"
        )

    return segments


def extract_segment(
    segment,
    output_path,
    progress=None
):

    start = segment["start"]

    end = segment["end"]

    duration = (
        end - start
    )

    command = [

        "ffmpeg",

        "-y",
        "-progress", "pipe:1",
        "-nostats",

        "-ss",
        str(start),

        "-i",
        VIDEO_FILE,

        "-t",
        str(duration),

        *video_encoder_args(),

        "-c:a",
        "aac",

        "-b:a",
        "192k",

        output_path
    ]

    # Keep diagnostic output in a temporary file so stderr cannot fill a pipe.
    with tempfile.TemporaryFile(mode='w+', encoding='utf-8', errors='replace') as errors:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=errors,
                                   text=True, encoding='utf-8', errors='replace')
        reported = 0.0
        try:
            for line in process.stdout:
                if line.startswith('out_time_us='):
                    try:
                        current = min(duration, max(0.0, int(line.split('=', 1)[1]) / 1_000_000))
                    except ValueError:
                        continue
                    if progress and current > reported:
                        progress.update(current - reported)
                        reported = current
            code = process.wait()
        finally:
            process.stdout.close()
            if process.poll() is None:
                process.kill()
                process.wait()
        if code:
            errors.seek(0)
            print(errors.read())
            if EXPORTACION_VIDEO == 'gpu':
                raise RuntimeError('FFmpeg no pudo exportar con GPU. Revisa el error anterior; '
                                   'puedes usar EXPORTACION_VIDEO = "cpu" en config.py.')
            raise RuntimeError('FFmpeg devolvió un error')
        if progress and reported < duration:
            progress.update(duration - reported)


def extract_all_segments(
    segments
):
    if (isinstance(EXPORTACIONES_SIMULTANEAS, bool) or not isinstance(EXPORTACIONES_SIMULTANEAS, int)
            or EXPORTACIONES_SIMULTANEAS not in (1, 2)):
        raise ValueError('EXPORTACIONES_SIMULTANEAS debe ser 1 o 2 en config.py.')
    print(f'\n[INFO] Extrayendo segmentos (hasta {EXPORTACIONES_SIMULTANEAS} a la vez)...\n')
    files = [os.path.join(TEMP_DIR, f'segment_{index}.mp4') for index in range(len(segments))]
    total = sum(max(0, segment['end'] - segment['start']) for segment in segments)
    lock = threading.Lock()
    with tqdm(total=total, unit='s', desc='Exportación de fragmentos') as bar:
        class SafeProgress:
            def update(self, amount):
                with lock:
                    # Two workers may report simultaneously; keep the display <= 100%.
                    bar.update(max(0, min(amount, bar.total - bar.n)))

        progress = SafeProgress()
        next_index = 0
        finished = 0
        with ThreadPoolExecutor(max_workers=EXPORTACIONES_SIMULTANEAS) as executor:
            pending = set()
            try:
                while next_index < len(segments) and len(pending) < EXPORTACIONES_SIMULTANEAS:
                    pending.add(executor.submit(extract_segment, segments[next_index], files[next_index], progress))
                    next_index += 1
                while pending:
                    done, pending = wait(pending, return_when=FIRST_COMPLETED)
                    # Check all completed work before submitting more after a failure.
                    for future in done:
                        future.result()
                    finished += len(done)
                    with lock:
                        bar.set_postfix_str(f'terminados {finished}/{len(segments)}')
                    while next_index < len(segments) and len(pending) < EXPORTACIONES_SIMULTANEAS:
                        pending.add(executor.submit(extract_segment, segments[next_index], files[next_index], progress))
                        next_index += 1
            finally:
                for future in pending:
                    future.cancel()
    # Keep chronological order even if the second worker finishes first.
    return files


def build_concat_file(
    files
):

    concat_file = os.path.join(
        TEMP_DIR,
        "concat.txt"
    )

    with open(
        concat_file,
        "w",
        encoding="utf-8"
    ) as file:

        for path in files:

            absolute = os.path.abspath(
                path
            )

            file.write(
                f"file '{absolute}'\n"
            )

    return concat_file


def merge_segments(
    files
):

    concat_file = build_concat_file(
        files
    )

    command = [

        "ffmpeg",

        "-y",

        "-f",
        "concat",

        "-safe",
        "0",

        "-i",
        concat_file,

        "-c",
        "copy",

        OUTPUT_VIDEO
    ]

    print()
    print(
        "[INFO] Uniendo segmentos..."
    )

    run_command(
        command
    )


def render_final_video():

    print()
    print("=" * 50)
    print("EXPORTACION FINAL")
    print("=" * 50)

    segments = validate_segments()

    video_encoder_args()  # Validate the chosen setting before creating temporary files.
    print('[INFO] Codificación de vídeo:', 'GPU NVIDIA (NVENC)' if EXPORTACION_VIDEO == 'gpu' else 'CPU (libx264)')

    create_temp_dir()

    try:
        files = extract_all_segments(segments)
        merge_segments(files)
    finally:
        shutil.rmtree(TEMP_DIR, ignore_errors=True)

    print()

    print(
        "[OK] Video generado:"
    )

    print(
        OUTPUT_VIDEO
    )

    print()
