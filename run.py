import argparse
import json
import time

from config import SEGMENTS_FILE
from modules.analyzer import run_analysis
from modules.chunker import create_chunks
from modules.ffmpeg_tools import render_final_video
from modules.transcriber import transcribe_video


def seconds_to_human(seconds):
    seconds = int(seconds)
    return f'{seconds // 3600:02}:{seconds % 3600 // 60:02}:{seconds % 60:02}'


def calculate_final_duration():
    with open(SEGMENTS_FILE, encoding='utf-8') as stream:
        return sum(segment['end'] - segment['start'] for segment in json.load(stream))


def main():
    parser = argparse.ArgumentParser(description='Prepara un primer montaje de un vídeo largo.')
    parser.add_argument('--reiniciar', action='store_true',
                        help='Vuelve a transcribir y analizar sin reutilizar el progreso anterior.')
    parser.add_argument('--sin-render', action='store_true',
                        help='Analiza y guarda los cortes sin exportar el vídeo.')
    args = parser.parse_args()
    started = time.monotonic()
    timings = []

    def stage(name, function):
        print(f'\n[{name}]', flush=True)
        before = time.monotonic()
        result = function()
        elapsed = time.monotonic() - before
        timings.append((name, elapsed))
        print(f'[TIEMPO] {name}: {seconds_to_human(elapsed)}')
        return result

    stage('TRANSCRIPCION', lambda: transcribe_video(restart=args.reiniciar))
    stage('CREACION DE BLOQUES', create_chunks)
    stage('ANALISIS IA', lambda: run_analysis(restart=args.reiniciar))
    duration = calculate_final_duration()
    if args.sin_render:
        print('\n[INFO] Análisis preparado; no se ha exportado el vídeo.')
    else:
        stage('RENDERIZADO', render_final_video)
    print('\n[RESUMEN]')
    for name, elapsed in timings:
        print(f'{name}: {seconds_to_human(elapsed)}')
    print(f'Duración seleccionada aproximada: {seconds_to_human(duration)}')
    print(f'Tiempo total: {seconds_to_human(time.monotonic() - started)}')


if __name__ == '__main__':
    main()
