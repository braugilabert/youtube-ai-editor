import argparse
import json
import time

from config import (SEGMENTS_FILE, MODO_EDICION, SOLO_VOZ_MARGEN_ANTES,
                    SOLO_VOZ_MARGEN_DESPUES, METADATOS_YOUTUBE)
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
    parser.add_argument('--solo-youtube', action='store_true',
                        help='Regenera las propuestas para el vídeo ya exportado y verificado.')
    parser.add_argument('--modo', choices=['ia', 'voz', 'importancia'], default=MODO_EDICION,
                        help='ia: selección editorial; voz: pausa; importancia: voz y puntuación.')
    args = parser.parse_args()
    if args.solo_youtube and (args.sin_render or args.reiniciar):
        parser.error('--solo-youtube no se puede combinar con --sin-render ni --reiniciar.')
    started = time.monotonic()
    timings = []

    descriptions = {
        'voz': 'SOLO VOZ: detecta voz y recorta pausas; no valora el contenido.',
        'importancia': 'VOZ E IMPORTANCIA: recorta pausas y valora la transcripción con IA.',
        'ia': 'IA: selecciona bloques de transcripción según su importancia.',
    }
    if args.modo not in descriptions:
        parser.error('MODO_EDICION debe ser "voz", "importancia" o "ia".')
    print(f'\n[MODO] {descriptions[args.modo]}', flush=True)

    def stage(name, function):
        print(f'\n[{name}]', flush=True)
        before = time.monotonic()
        result = function()
        elapsed = time.monotonic() - before
        timings.append((name, elapsed))
        print(f'[TIEMPO] {name}: {seconds_to_human(elapsed)}')
        return result

    if args.solo_youtube:
        from modules.youtube_metadata import validate_youtube_source, generate_youtube_metadata
        try:
            stage('COMPROBACION DEL MONTAJE', validate_youtube_source)
            stage('TRANSCRIPCION PARA YOUTUBE', transcribe_video)
            stage('PROPUESTAS PARA YOUTUBE', generate_youtube_metadata)
        except Exception as error:
            print(f'\n[ERROR] No se pudieron regenerar las propuestas: {error}')
            print('[AVISO] Los archivos de propuestas anteriores pueden corresponder a otra ejecución.')
            raise SystemExit(1) from error
        print(f'\nTiempo total: {seconds_to_human(time.monotonic() - started)}')
        return

    if args.modo in ('voz', 'importancia'):
        from modules.voice_cuts import detect_voice
        if args.modo == 'voz':
            voice_segments = stage('DETECCION DE VOZ',
                                   lambda: detect_voice(SOLO_VOZ_MARGEN_ANTES, SOLO_VOZ_MARGEN_DESPUES))
        else:
            voice_segments = stage('DETECCION DE VOZ', detect_voice)
    if args.modo in ('ia', 'importancia'):
        stage('TRANSCRIPCION', lambda: transcribe_video(restart=args.reiniciar))
        stage('CREACION DE BLOQUES', create_chunks)
        stage('ANALISIS IA', lambda: run_analysis(restart=args.reiniciar,
                                                  create_preview=args.modo == 'ia'))
    if args.modo == 'importancia':
        from modules.importance_cuts import build_importance_cuts
        stage('CORTES POR IMPORTANCIA', lambda: build_importance_cuts(voice_segments))
    duration = calculate_final_duration()
    if args.sin_render:
        print('\n[INFO] Análisis preparado; no se ha exportado el vídeo.')
    else:
        stage('RENDERIZADO', render_final_video)
        try:
            from modules.youtube_metadata import save_youtube_source
            save_youtube_source()
        except (OSError, ValueError, TypeError, KeyError) as error:
            print(f'[AVISO] No se pudo guardar la identificación del montaje: {error}. '
                  'No se podrán regenerar las propuestas sin volver a exportar.')
        if METADATOS_YOUTUBE:
            try:
                # El modo solo voz no transcribe durante la selección de cortes.
                if args.modo == 'voz':
                    stage('TRANSCRIPCION PARA YOUTUBE',
                          lambda: transcribe_video(restart=args.reiniciar))
                from modules.youtube_metadata import generate_youtube_metadata
                stage('PROPUESTAS PARA YOUTUBE', generate_youtube_metadata)
            except Exception as error:
                # El vídeo ya está exportado: un fallo de metadatos no lo invalida.
                print(f'\n[AVISO] No se pudieron generar las propuestas de YouTube: {error}')
                print('[AVISO] El vídeo exportado está disponible. Los archivos de propuestas '
                      'anteriores pueden corresponder a otra ejecución; no los uses sin comprobarlos.')
    print('\n[RESUMEN]')
    for name, elapsed in timings:
        print(f'{name}: {seconds_to_human(elapsed)}')
    print(f'Duración seleccionada aproximada: {seconds_to_human(duration)}')
    print(f'Tiempo total: {seconds_to_human(time.monotonic() - started)}')


if __name__ == '__main__':
    main()
