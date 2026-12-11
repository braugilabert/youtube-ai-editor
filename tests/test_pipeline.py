import json
import os
import tempfile
import io
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from modules import analyzer, chunker, ffmpeg_tools, ollama_editor, transcriber, voice_cuts, importance_cuts


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.chunk = {'start': 0, 'end': 10, 'duration': 10,
                      'segments': [{'text': 'Un momento importante'}]}

    def test_long_gap_splits_chunks(self):
        transcript = [{'start': 10, 'end': 20, 'text': 'Inicio'},
                      {'start': 200, 'end': 210, 'text': 'Final'}]
        transcript_path = os.path.join(self.temp.name, 'transcript.json')
        with open(transcript_path, 'w') as stream:
            json.dump(transcript, stream)
        with patch.object(chunker, 'TRANSCRIPT_FILE', transcript_path), \
             patch.object(chunker, 'CHUNKS_FILE', os.path.join(self.temp.name, 'chunks.json')):
            chunks = chunker.create_chunks()
        self.assertEqual([(x['start'], x['end']) for x in chunks], [(10, 20), (200, 210)])

    def test_ollama_request_disables_thinking_when_configured(self):
        with patch.object(ollama_editor, 'OLLAMA_THINK', False), \
             patch.object(ollama_editor.requests, 'post') as post:
            ollama_editor.call_ollama('texto')
        self.assertIs(post.call_args.kwargs['json']['think'], False)

    def test_ollama_valid_response(self):
        response = {'response': '{"score": 9, "keep": true, "reason": "interesante"}'}
        with patch.object(ollama_editor, 'call_ollama', return_value=response):
            self.assertTrue(ollama_editor.analyze_chunk(self.chunk)['keep'])

    def test_ollama_invalid_boolean_fails(self):
        response = {'response': '{"score": 9, "keep": "false", "reason": "descartar"}'}
        with patch.object(ollama_editor, 'call_ollama', return_value=response):
            with self.assertRaisesRegex(RuntimeError, 'booleano'):
                ollama_editor.analyze_chunk(self.chunk)

    def test_ollama_connection_error_fails(self):
        with patch.object(ollama_editor, 'call_ollama', side_effect=ollama_editor.requests.ConnectionError('sin conexión')):
            with self.assertRaisesRegex(RuntimeError, 'sin conexión'):
                ollama_editor.analyze_chunk(self.chunk)

    def test_analysis_adds_context_and_merges_overlaps(self):
        chunks = [dict(self.chunk, start=5, end=10), dict(self.chunk, start=25, end=30)]
        chunks_path = os.path.join(self.temp.name, 'chunks.json')
        with open(chunks_path, 'w') as stream:
            json.dump(chunks, stream)
        def decision(chunk):
            return {'start': chunk['start'], 'end': chunk['end'],
                    'score': 8, 'keep': True, 'reason': 'interesante'}
        with patch.object(analyzer, 'CHUNKS_FILE', chunks_path), \
             patch.object(analyzer, 'DECISIONS_FILE', os.path.join(self.temp.name, 'decisions.json')), \
             patch.object(analyzer, 'SEGMENTS_FILE', os.path.join(self.temp.name, 'segments.json')), \
             patch.object(analyzer, 'MIN_SCORE', 5), \
             patch.object(analyzer, 'PRE_ROLL_SECONDS', 15), \
             patch.object(analyzer, 'POST_ROLL_SECONDS', 1), \
             patch.object(analyzer.ollama_editor, 'analyze_batch', side_effect=lambda batch: [decision(x) for x in batch]):
            self.assertEqual(analyzer.run_analysis(), [{'start': 0, 'end': 31}])

    def test_analysis_resumes_after_failure_and_invalidates_changed_chunks(self):
        chunks = [dict(self.chunk, start=0, end=10), dict(self.chunk, start=20, end=30)]
        path = os.path.join(self.temp.name, 'chunks.json')
        with open(path, 'w') as stream:
            json.dump(chunks, stream)
        decision = {'start': 0, 'end': 10, 'score': 8, 'keep': True, 'reason': 'bien'}
        second = dict(decision, start=20, end=30)
        with patch.object(analyzer, 'CHUNKS_FILE', path), \
             patch.object(analyzer, 'DECISIONS_FILE', os.path.join(self.temp.name, 'decisions.json')), \
             patch.object(analyzer, 'SEGMENTS_FILE', os.path.join(self.temp.name, 'segments.json')), \
             patch.object(analyzer, 'OLLAMA_BATCH_SIZE', 1), \
             patch.object(analyzer.ollama_editor, 'analyze_batch', side_effect=[[decision], RuntimeError('fallo')]) as analyze:
            with self.assertRaises(RuntimeError):
                analyzer.run_analysis()
            self.assertEqual(analyze.call_count, 2)
            analyze.reset_mock()
            analyze.side_effect = [[second]]
            analyzer.run_analysis()
            self.assertEqual(analyze.call_count, 1)
            chunks[0]['segments'] = [{'text': 'cambio'}]
            with open(path, 'w') as stream:
                json.dump(chunks, stream)
            analyze.reset_mock()
            analyze.side_effect = [[decision], [second]]
            analyzer.run_analysis()
            self.assertEqual(analyze.call_count, 2)

    def test_transcript_reused_only_for_same_video_and_model(self):
        video = os.path.join(self.temp.name, 'video.mp4')
        transcript_path = os.path.join(self.temp.name, 'transcript.json')
        with open(video, 'wb') as stream:
            stream.write(b'video')
        with patch.object(transcriber, 'limit_transcript_to_video', side_effect=lambda x: x), \
             patch.object(transcriber, 'VIDEO_FILE', video), \
             patch.object(transcriber, 'TRANSCRIPT_FILE', transcript_path):
            transcript = [{'start': 0, 'end': 1, 'text': 'hola'}]
            from modules.checkpoint import digest, write_json
            write_json(transcript_path, transcript)
            write_json(transcript_path + '.meta.json', {'identity': transcriber.video_identity(),
                                                       'transcript_hash': digest(transcript)})
            self.assertEqual(transcriber.transcribe_video(), transcript)
            with patch.object(transcriber, 'WHISPER_MODEL', 'other-model'):
                self.assertNotEqual(transcriber.video_identity()['model'],
                                    transcriber.read_json(transcript_path + '.meta.json')['identity']['model'])

    def test_merge_nearby_segments(self):
        segments = [{'start': 0, 'end': 10}, {'start': 13, 'end': 20},
                    {'start': 30, 'end': 40}]
        self.assertEqual(analyzer.merge_segments(segments), segments)

    def test_transcript_cannot_extend_past_video(self):
        stream = SimpleNamespace(type='video', duration=67, time_base=1)
        container = SimpleNamespace(streams=[stream])
        with patch.object(transcriber.av, 'open') as open_video:
            open_video.return_value.__enter__.return_value = container
            transcript = [{'start': 60, 'end': 70, 'text': 'fin'},
                          {'start': 75, 'end': 80, 'text': 'fuera'}]
            self.assertEqual(transcriber.limit_transcript_to_video(transcript),
                             [{'start': 60, 'end': 67, 'text': 'fin'}])

    def test_batch_checks_ids_and_falls_back_when_results_missing(self):
        chunks = [self.chunk, dict(self.chunk, start=10, end=20)]
        bad = {'response': '{"resultados":[{"id":0,"score":8,"keep":true,"reason":"x"},{"id":0,"score":8,"keep":true,"reason":"x"}]}'}
        with patch.object(ollama_editor, 'call_ollama', return_value=bad), \
             patch.object(ollama_editor, 'analyze_chunk', side_effect=lambda c: {'start': c['start']}) as single:
            self.assertEqual(ollama_editor.analyze_batch(chunks), [{'start': 0}, {'start': 10}])
            self.assertEqual(single.call_count, 2)

    def test_batch_matches_results_to_original_ids(self):
        chunks = [self.chunk, dict(self.chunk, start=10, end=20)]
        good = {'response': '{"resultados":[{"id":1,"score":4,"keep":false,"reason":"b"},{"id":0,"score":8,"keep":true,"reason":"a"}]}'}
        with patch.object(ollama_editor, 'call_ollama', return_value=good):
            results = ollama_editor.analyze_batch(chunks)
        self.assertEqual([(x['start'], x['score']) for x in results], [(0, 8), (10, 4)])

    def test_voice_detection_keeps_correct_offset_across_windows(self):
        stream = SimpleNamespace(type='video', duration=61, time_base=1)
        container = SimpleNamespace(streams=[stream])
        # Sixty seconds followed by one second of PCM; fake VAD marks speech in each.
        raw = io.BytesIO(b'\0' * (16000 * 2 * 61))
        process = SimpleNamespace(stdout=raw, wait=lambda: 0, poll=lambda: 0)
        result = [[{'start': 16000, 'end': 32000}], [{'start': 0, 'end': 8000}]]
        path = os.path.join(self.temp.name, 'voice.json')
        with patch.object(voice_cuts.av, 'open') as op, \
             patch.object(voice_cuts.subprocess, 'Popen', return_value=process), \
             patch.object(voice_cuts, 'get_speech_timestamps', side_effect=result), \
             patch.object(voice_cuts, 'SEGMENTS_FILE', path):
            op.return_value.__enter__.return_value = container
            cuts = voice_cuts.detect_voice()
        self.assertEqual(cuts, [{'start': 0, 'end': 2.25}, {'start': 59.0, 'end': 60.75}])

    def test_voice_padding_merges_overlaps(self):
        stream = SimpleNamespace(type='video', duration=10, time_base=1)
        process = SimpleNamespace(stdout=io.BytesIO(b'\0' * (16000 * 2 * 10)),
                                  wait=lambda: 0, poll=lambda: 0)
        parts = [{'start': 32000, 'end': 48000}, {'start': 80000, 'end': 96000}]
        with patch.object(voice_cuts.av, 'open') as op, \
             patch.object(voice_cuts.subprocess, 'Popen', return_value=process), \
             patch.object(voice_cuts, 'VOZ_MARGEN_ANTES', 3.0), \
             patch.object(voice_cuts, 'get_speech_timestamps', return_value=parts), \
             patch.object(voice_cuts, 'SEGMENTS_FILE', os.path.join(self.temp.name, 'voice.json')):
            op.return_value.__enter__.return_value = SimpleNamespace(streams=[stream])
            self.assertEqual(voice_cuts.detect_voice(), [{'start': 0, 'end': 6.25}])

    def test_solo_voice_uses_its_own_margins(self):
        stream = SimpleNamespace(type='video', duration=10, time_base=1)
        process = SimpleNamespace(stdout=io.BytesIO(b'\0' * (16000 * 2 * 10)),
                                  wait=lambda: 0, poll=lambda: 0)
        with patch.object(voice_cuts.av, 'open') as op, \
             patch.object(voice_cuts.subprocess, 'Popen', return_value=process), \
             patch.object(voice_cuts, 'get_speech_timestamps', return_value=[{'start': 80000, 'end': 96000}]), \
             patch.object(voice_cuts, 'SEGMENTS_FILE', os.path.join(self.temp.name, 'voice.json')):
            op.return_value.__enter__.return_value = SimpleNamespace(streams=[stream])
            self.assertEqual(voice_cuts.detect_voice(2, 1), [{'start': 3, 'end': 7}])

    def test_importance_adapts_cuts_and_keeps_unscored_voice(self):
        voice = [{'start': 0, 'end': 10}, {'start': 12, 'end': 22},
                 {'start': 27, 'end': 29}]
        decisions = [{'start': 2, 'end': 5, 'score': 2, 'keep': True},
                     {'start': 5, 'end': 10, 'score': 5, 'keep': True},
                     {'start': 15, 'end': 20, 'score': 8, 'keep': True}]
        result = importance_cuts.select_importance_cuts(voice, decisions, 30)
        self.assertEqual(result, [{'start': 0, 'end': 2}, {'start': 5, 'end': 10},
                                  {'start': 12, 'end': 22}, {'start': 27, 'end': 29}])

    def test_high_importance_context_is_clipped_to_video(self):
        decisions = [{'start': 1, 'end': 9, 'score': 9, 'keep': True}]
        result = importance_cuts.select_importance_cuts([{'start': 1, 'end': 9}], decisions, 9.5)
        self.assertEqual(result, [{'start': 0, 'end': 9.5}])

    def test_long_silence_removed_even_when_block_is_important(self):
        decisions = [{'start': 0, 'end': 20, 'score': 9, 'keep': True}]
        voice = [{'start': 0, 'end': 1}, {'start': 15, 'end': 16}]
        result = importance_cuts.select_importance_cuts(voice, decisions, 20)
        self.assertEqual(result, [{'start': 0, 'end': 1.75}, {'start': 13, 'end': 16.75}])

    def test_importance_discards_rejected_speech_but_keeps_unscored(self):
        voice = [{'start': 0, 'end': 10}]
        decisions = [{'start': 3, 'end': 6, 'score': 8, 'keep': False}]
        self.assertEqual(importance_cuts.select_importance_cuts(voice, decisions, 10),
                         [{'start': 0, 'end': 3}, {'start':  6, 'end': 10}])

    def test_temp_files_removed_on_render_failure(self):
        temp_dir = os.path.join(self.temp.name, 'segments')
        with patch.object(ffmpeg_tools, 'TEMP_DIR', temp_dir), \
             patch.object(ffmpeg_tools, 'validate_segments', return_value=[{'start': 0, 'end': 1}]), \
             patch.object(ffmpeg_tools, 'extract_all_segments', side_effect=RuntimeError('ffmpeg')):
            with self.assertRaises(RuntimeError):
                ffmpeg_tools.render_final_video()
        self.assertFalse(os.path.exists(temp_dir))

    def test_parallel_export_keeps_original_order_when_second_finishes_first(self):
        started = threading.Event()
        order = []
        segments = [{'start': 0, 'end': 1}, {'start': 1, 'end': 2}]
        def fake_extract(segment, path, progress):
            if segment['start'] == 0:
                self.assertTrue(started.wait(3), 'No se inició el segundo fragmento')
                time.sleep(0.05)
            else:
                started.set()
            order.append(segment['start'])
            progress.update(1)
        with patch.object(ffmpeg_tools, 'TEMP_DIR', self.temp.name), \
             patch.object(ffmpeg_tools, 'EXPORTACIONES_SIMULTANEAS', 2), \
             patch.object(ffmpeg_tools, 'extract_segment', side_effect=fake_extract):
            files = ffmpeg_tools.extract_all_segments(segments)
        self.assertEqual(order, [1, 0])
        self.assertEqual([os.path.basename(f) for f in files], ['segment_0.mp4', 'segment_1.mp4'])

    def test_parallel_failure_stops_submitting_and_waits_for_running_work(self):
        second_started = threading.Event()
        finished = threading.Event()
        started = []
        segments = [{'start': i, 'end': i + 1} for i in range(5)]
        def fake_extract(segment, path, progress):
            started.append(segment['start'])
            if segment['start'] == 0:
                self.assertTrue(second_started.wait(3))
                raise RuntimeError('fallo de exportación')
            second_started.set()
            time.sleep(0.1)
            finished.set()
        with patch.object(ffmpeg_tools, 'TEMP_DIR', self.temp.name), \
             patch.object(ffmpeg_tools, 'EXPORTACIONES_SIMULTANEAS', 2), \
             patch.object(ffmpeg_tools, 'extract_segment', side_effect=fake_extract):
            with self.assertRaisesRegex(RuntimeError, 'fallo'):
                ffmpeg_tools.extract_all_segments(segments)
        self.assertEqual(set(started), {0, 1})
        self.assertTrue(finished.is_set())


if __name__ == '__main__':
    unittest.main()
