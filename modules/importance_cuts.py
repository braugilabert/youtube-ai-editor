"""Combina voz con puntuaciones editoriales para conservar contexto variable."""
import av

from config import (VIDEO_FILE, DECISIONS_FILE, SEGMENTS_FILE, IMPORTANCIA_MINIMA,
                    IMPORTANCIA_ALTA, IMPORTANCIA_CONTEXTO_ANTES,
                    IMPORTANCIA_CONTEXTO_DESPUES, VOZ_MARGEN_ANTES, VOZ_MARGEN_DESPUES)
from modules.checkpoint import read_json, write_json


def _union(intervals):
    merged = []
    for item in sorted(intervals, key=lambda x: x['start']):
        if item['end'] <= item['start']:
            continue
        if merged and item['start'] <= merged[-1]['end']:
            merged[-1]['end'] = max(merged[-1]['end'], item['end'])
        else:
            merged.append({'start': item['start'], 'end': item['end']})
    return merged


def _difference_seconds(first, second):
    """Duración de la unión de first que no aparece en la unión de second."""
    a, b = _union(first), _union(second)
    total = 0.0
    index = 0
    for interval in a:
        cursor, end = interval['start'], interval['end']
        while index < len(b) and b[index]['end'] <= cursor:
            index += 1
        j = index
        while j < len(b) and b[j]['start'] < end:
            if b[j]['start'] > cursor:
                total += min(end, b[j]['start']) - cursor
            cursor = max(cursor, b[j]['end'])
            if cursor >= end:
                break
            j += 1
        if cursor < end:
            total += end - cursor
    return total


def importance_summary(voice, final):
    """Compare against detected voice plus its margins, not against raw speech."""
    voice_time = sum(s['end'] - s['start'] for s in _union(voice))
    final_time = sum(s['end'] - s['start'] for s in _union(final))
    return {'voice': voice_time, 'removed': _difference_seconds(voice, final),
            'added': _difference_seconds(final, voice), 'final': final_time}


def _duration(seconds):
    seconds = int(round(seconds))
    return f'{seconds // 3600:02}:{seconds % 3600 // 60:02}:{seconds % 60:02}'


def select_importance_cuts(voice, decisions, duration):
    if not 0 <= IMPORTANCIA_MINIMA <= IMPORTANCIA_ALTA <= 10:
        raise ValueError('Revisa los umbrales de importancia en config.py.')
    if min(IMPORTANCIA_CONTEXTO_ANTES, IMPORTANCIA_CONTEXTO_DESPUES) < 0:
        raise ValueError('El contexto de importancia no puede ser negativo.')
    cuts = []
    # La puntuación se aplica solo a sus tiempos. La voz sin puntuación se conserva.
    for speech in voice:
        start, end = max(0, speech['start']), min(duration, speech['end'])
        overlaps = [d for d in decisions if d['start'] < end and d['end'] > start]
        boundaries = {start, end}
        for d in overlaps:
            boundaries.add(max(start, d['start']))
            boundaries.add(min(end, d['end']))
        points = sorted(boundaries)
        for left, right in zip(points, points[1:]):
            active = [d for d in overlaps if d['start'] < right and d['end'] > left]
            if not active or any(d['keep'] and d['score'] >= IMPORTANCIA_MINIMA for d in active):
                high = any(d['keep'] and d['score'] >= IMPORTANCIA_ALTA for d in active)
                # La voz ya incluye los márgenes de VOZ_MARGEN_*. Añadimos solo
                # la diferencia, evitando duplicarlos en los momentos destacados.
                before = max(0, IMPORTANCIA_CONTEXTO_ANTES - VOZ_MARGEN_ANTES) if high else 0
                after = max(0, IMPORTANCIA_CONTEXTO_DESPUES - VOZ_MARGEN_DESPUES) if high else 0
                cuts.append({'start': max(0, left - before), 'end': min(duration, right + after)})

    cuts = sorted((c for c in cuts if c['end'] > c['start']), key=lambda c: c['start'])
    merged = []
    for cut in cuts:
        if merged and cut['start'] <= merged[-1]['end']:
            merged[-1]['end'] = max(merged[-1]['end'], cut['end'])
        else:
            merged.append(cut.copy())
    return merged


def build_importance_cuts(voice):
    decisions = read_json(DECISIONS_FILE)
    if not isinstance(decisions, list) or not decisions:
        raise ValueError('No hay puntuaciones válidas para seleccionar los cortes.')
    with av.open(VIDEO_FILE) as container:
        video = next((s for s in container.streams if s.type == 'video'), None)
        if video is None or video.duration is None:
            raise ValueError('No se pudo determinar la duración del vídeo.')
        duration = float(video.duration * video.time_base)
    segments = select_importance_cuts(voice, decisions, duration)
    if not segments:
        raise ValueError('Ningún fragmento ha alcanzado la importancia mínima; baja IMPORTANCIA_MINIMA.')
    write_json(SEGMENTS_FILE, segments)
    summary = importance_summary(voice, segments)
    delta = summary['final'] - summary['voice']
    print('\n[RESUMEN DE CORTES]')
    print(f"Selección inicial por voz, con márgenes: {_duration(summary['voice'])}")
    print(f"Quitado de esa selección tras valorar la importancia: {_duration(summary['removed'])}")
    print(f"Contexto añadido fuera de esa selección: {_duration(summary['added'])}")
    print(f"Diferencia neta: {'+' if delta >= 0 else '-'}{_duration(abs(delta))}")
    print(f"Selección final: {_duration(summary['final'])} en {len(segments)} fragmentos")
    print('[INFO] La selección inicial incluye márgenes y no equivale solo a voz hablada.')
    return segments
