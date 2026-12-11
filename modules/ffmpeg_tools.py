import json
import os
import shutil
import subprocess
import tempfile
from tqdm import tqdm

from config import (
    VIDEO_FILE,
    SEGMENTS_FILE,
    OUTPUT_VIDEO
)

TEMP_DIR = "output/temp_segments"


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

        "-c:v",
        "libx264",

        "-preset",
        "fast",

        "-crf",
        "23",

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
            raise RuntimeError('FFmpeg devolvió un error')
        if progress and reported < duration:
            progress.update(duration - reported)


def extract_all_segments(
    segments
):

    files = []

    print()
    print(
        "[INFO] Extrayendo segmentos..."
    )
    print()

    total = sum(max(0, segment['end'] - segment['start']) for segment in segments)
    with tqdm(total=total, unit='s', desc='Exportación de fragmentos') as progress:
      for index, segment in enumerate(segments):

        output_file = os.path.join(
            TEMP_DIR,
            f"segment_{index}.mp4"
        )

        progress.set_postfix_str(f'fragmento {index + 1}/{len(segments)}')

        extract_segment(
            segment,
            output_file,
            progress
        )

        files.append(
            output_file
        )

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
