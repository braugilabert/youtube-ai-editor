import json
import os
import tempfile
import unittest
from unittest.mock import patch

from modules import youtube_metadata as metadata
import run as editor_run


class YouTubeMetadataTests(unittest.TestCase):
    def test_timeline_and_transcript_follow_cuts_and_partial_phrases(self):
        timeline = metadata.build_timeline([{'start': 2, 'end': 5}, {'start': 10, 'end': 14}], duration=6)
        self.assertEqual(timeline[1], {'original_start': 10, 'original_end': 13,
                                       'final_start': 3, 'final_end': 6})
        phrases = [{'start': 0, 'end': 1, 'text': 'eliminada'},
                   {'start': 4, 'end': 11, 'text': 'frase cortada'},
                   {'start': 11, 'end': 12, 'text': 'conservada'}]
        result = metadata.map_transcript(phrases, timeline)
        self.assertEqual([(x['start'], x['end'], x['partial']) for x in result],
                         [(2, 3, True), (3, 4, True), (4, 5, False)])
        self.assertNotIn('eliminada', [x['text'] for x in result])

    def test_invalid_or_overlapping_cuts_are_rejected(self):
        for cuts in ([{'start': 2, 'end': 1}], [{'start': 0, 'end': 2}, {'start': 1, 'end': 3}]):
            with self.subTest(cuts=cuts), self.assertRaises(ValueError):
                metadata.build_timeline(cuts)

    def test_chapters_use_final_timeline_and_youtube_spacing(self):
        windows = metadata.chapter_windows([{'start': 100, 'text': 'segundo tema'}], 300)
        self.assertEqual([w['start'] for w in windows], [0, 100, 200])
        self.assertEqual(windows[1]['candidates'][0]['text'], 'segundo tema')
        self.assertEqual(metadata.timestamp(0), '0:00')
        self.assertEqual(metadata.timestamp(61), '1:01')
        self.assertEqual(metadata.timestamp(3661), '1:01:01')

    def test_long_video_chapters_start_at_speech_with_ten_second_spacing(self):
        phrases = [{'start': 606, 'text': 'tema uno'}, {'start': 1204, 'text': 'tema dos'},
                   {'start': 3606, 'text': 'tema avanzado'}]
        windows = metadata.chapter_windows(phrases, 4200)
        starts = [w['start'] for w in windows]
        self.assertEqual(starts[0], 0)
        self.assertTrue(all(b - a >= 10 for a, b in zip(starts, starts[1:])))
        self.assertGreaterEqual(4200 - starts[-1], 10)
        self.assertIn(606, starts)

    def test_short_video_explains_youtube_chapter_limit(self):
        proposal = {'titulos': ['Título'], 'descripcion': 'Descripción',
                    'hashtags': ['prueba'], 'palabras_clave': ['prueba']}
        text = metadata.render_markdown(metadata.chapter_windows([], 20), {}, proposal)
        self.assertIn('0:00 Inicio', text)
        self.assertIn('este vídeo es demasiado corto', text)

    @patch.object(metadata, 'call_ollama')
    def test_proposals_are_bounded_and_rendered_without_inventing_empty_chapters(self, call):
        call.side_effect = [
            {'response': json.dumps({'capitulos': [{'id': 0, 'frase_ref': 0, 'nombre': 'La cueva', 'resumen': 'Exploran una cueva'}]})},
            {'response': json.dumps({'titulos': ['La cueva'], 'descripcion': 'Una exploración.',
                                     'hashtags': ['cueva'], 'palabras_clave': ['aventura']})},
        ]
        windows = [{'id': 0, 'start': 0, 'candidates': [{'ref': 0, 'start': 0, 'text': 'Exploramos la cueva'}]},
                   {'id': 1, 'start': 60, 'candidates': []}]
        descriptions, proposal = metadata.generate_proposals(windows)
        text = metadata.render_markdown(windows, descriptions, proposal)
        self.assertIn('## Momentos', text)
        self.assertIn('0:00 Inicio', text)
        self.assertIn('1:00 Parte 2', text)
        self.assertIn('#cueva', text)
        self.assertIn('parcialmente cortadas', text)

    @patch.object(metadata, 'call_ollama')
    def test_incomplete_ia_response_does_not_create_fabricated_proposals(self, call):
        call.return_value = {'response': '{"capitulos": []}'}
        with self.assertRaisesRegex(ValueError, 'omitió'):
            metadata.generate_proposals([{'id': 0, 'start': 0,
                                          'candidates': [{'ref': 0, 'start': 0, 'text': 'voz'}]}])

    @patch.object(metadata, 'call_ollama')
    def test_selected_phrase_determines_chapter_time(self, call):
        windows = [{'id': 0, 'start': 0, 'candidates': []},
                   {'id': 1, 'start': 574, 'candidates': [
                       {'ref': 0, 'start': 574, 'text': 'Tenemos un ejército'},
                       {'ref': 1, 'start': 619, 'text': 'Hemos capturado tres galeras'}]}]
        call.side_effect = [
            {'response': json.dumps({'capitulos': [{'id': 1, 'frase_ref': 1,
                                                    'nombre': 'Captura de galeras',
                                                    'resumen': 'Se capturan galeras'}]})},
            {'response': json.dumps({'titulos': ['Título'], 'descripcion': 'Descripción',
                                     'hashtags': ['prueba'], 'palabras_clave': ['galeras']})},
        ]
        descriptions, proposal = metadata.generate_proposals(windows)
        text = metadata.render_markdown(windows, descriptions, proposal)
        self.assertIn('10:19 Hemos capturado tres galeras', text)
        self.assertNotIn('9:34 Captura de galeras', text)
        self.assertIn('Hemos capturado tres galeras', call.call_args_list[-1].args[0])
        self.assertNotIn('Se capturan galeras', call.call_args_list[-1].args[0])

    @patch.object(metadata, 'call_ollama')
    def test_chapter_title_cannot_invent_a_battle(self, call):
        windows = [{'id': 1, 'start': 100, 'candidates': [
            {'ref': 0, 'start': 120, 'text': 'Madre mía, contra 30.000 egipcios'}]}]
        call.side_effect = [
            {'response': json.dumps({'capitulos': [{'id': 1, 'frase_ref': 0,
                        'nombre': 'Batalla contra 30.000 egipcios', 'resumen': 'Menciona egipcios'}]})},
            {'response': json.dumps({'titulos': ['Título'], 'descripcion': 'Descripción',
                        'hashtags': ['prueba'], 'palabras_clave': ['egipcios']})},
        ]
        descriptions, _ = metadata.generate_proposals(windows)
        self.assertEqual(descriptions[1]['nombre'], 'Madre mía, contra 30.000 egipcios')

    @patch.object(metadata, 'call_ollama')
    def test_rejects_reference_to_nonexistent_phrase(self, call):
        call.return_value = {'response': json.dumps({'capitulos': [
            {'id': 1, 'frase_ref': 55, 'nombre': 'Algo', 'resumen': 'Algo'}]})}
        with self.assertRaisesRegex(ValueError, 'frase válida'):
            metadata.generate_proposals([{'id': 1, 'start': 10, 'candidates': [
                {'ref': 0, 'start': 10, 'text': 'Algo'}]}])

    def test_candidate_selection_excludes_cut_phrases_and_keeps_safe_spacing(self):
        phrases = [{'start': 100, 'text': 'parcial', 'partial': True},
                   {'start': 120, 'text': 'completa', 'partial': False},
                   {'start': 198, 'text': 'demasiado tarde', 'partial': False}]
        candidates = metadata._chapter_candidates(phrases, 100, 200)
        self.assertEqual([(x['start'], x['text']) for x in candidates], [(120, 'completa')])

    @patch.object(metadata, 'call_ollama')
    def test_invalid_batch_retries_each_chapter_without_losing_valid_results(self, call):
        windows = [{'id': i, 'start': i * 60, 'candidates': [
            {'ref': 0, 'start': i * 60, 'text': f'Frase {i}'}]} for i in range(2)]
        call.side_effect = [
            {'response': '{"capitulos": []}'},
            {'response': json.dumps({'capitulos': [{'id': 0, 'frase_ref': 0,
                        'nombre': 'Frase 0', 'resumen': 'Resumen 0'}]})},
            {'response': json.dumps({'capitulos': [{'id': 1, 'frase_ref': 0,
                        'nombre': 'Frase 1', 'resumen': 'Resumen 1'}]})},
            {'response': json.dumps({'titulos': ['Título'], 'descripcion': 'Descripción',
                        'hashtags': ['prueba'], 'palabras_clave': ['prueba']})},
        ]
        descriptions, _ = metadata.generate_proposals(windows)
        self.assertEqual(set(descriptions), {0, 1})
        self.assertEqual(call.call_count, 4)

    def test_chapter_batches_keep_prompts_bounded(self):
        windows = [{'id': i, 'start': i * 100, 'candidates': [
            {'ref': j, 'start': i * 100, 'text': 'a' * 100} for j in range(16)]}
                   for i in range(8)]
        batches = metadata._chapter_batches(windows)
        self.assertEqual(sum(map(len, batches)), 8)
        for batch in batches:
            self.assertLessEqual(len(json.dumps([metadata._chapter_entry(w) for w in batch],
                                                ensure_ascii=False)), 4700)

    def test_regeneration_rejects_changed_cuts_or_output(self):
        with tempfile.TemporaryDirectory() as root:
            output = os.path.join(root, 'montaje.mp4')
            cuts = os.path.join(root, 'cortes.json')
            with open(output, 'wb') as stream:
                stream.write(b'video de prueba')
            metadata.write_json(cuts, [{'start': 0, 'end': 5}])
            with patch.object(metadata, 'OUTPUT_VIDEO', output), \
                 patch.object(metadata, 'SEGMENTS_FILE', cuts), \
                 patch.object(metadata, 'video_identity', return_value={'video': 'original'}):
                metadata.save_youtube_source()
                metadata.validate_youtube_source()
                metadata.write_json(cuts, [{'start': 1, 'end': 5}])
                with self.assertRaisesRegex(ValueError, 'han cambiado'):
                    metadata.validate_youtube_source()
                metadata.write_json(cuts, [{'start': 0, 'end': 5}])
                with open(output, 'ab') as stream:
                    stream.write(b'cambio')
                with self.assertRaisesRegex(ValueError, 'han cambiado'):
                    metadata.validate_youtube_source()

    def test_regenerate_only_checks_before_transcribing_and_does_not_render(self):
        with patch('sys.argv', ['run.py', '--solo-youtube']), \
             patch.object(editor_run, 'METADATOS_YOUTUBE', False), \
             patch.object(metadata, 'validate_youtube_source') as validate, \
             patch.object(editor_run, 'transcribe_video') as transcribe, \
             patch.object(metadata, 'generate_youtube_metadata') as generate, \
             patch.object(editor_run, 'render_final_video') as render:
            editor_run.main()
        validate.assert_called_once()
        transcribe.assert_called_once()
        generate.assert_called_once()
        render.assert_not_called()

    def test_regenerate_only_stops_on_mismatched_cuts(self):
        with patch('sys.argv', ['run.py', '--solo-youtube']), \
             patch.object(metadata, 'validate_youtube_source', side_effect=ValueError('cortes cambiados')), \
             patch.object(editor_run, 'transcribe_video') as transcribe, \
             patch.object(metadata, 'generate_youtube_metadata') as generate, \
             patch.object(editor_run, 'render_final_video') as render:
            with self.assertRaises(SystemExit) as error:
                editor_run.main()
        self.assertEqual(error.exception.code, 1)
        transcribe.assert_not_called()
        generate.assert_not_called()
        render.assert_not_called()


if __name__ == '__main__':
    unittest.main()
