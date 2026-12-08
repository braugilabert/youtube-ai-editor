import json
import os
import tempfile
import unittest
from unittest.mock import patch

from modules import analyzer, chunker, ffmpeg_tools, ollama_editor, transcriber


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
             patch.object(analyzer, 'analyze_chunk', side_effect=decision):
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
             patch.object(analyzer, 'analyze_chunk', side_effect=[decision, RuntimeError('fallo')]) as analyze:
            with self.assertRaises(RuntimeError):
                analyzer.run_analysis()
            self.assertEqual(analyze.call_count, 2)
            analyze.reset_mock()
            analyze.side_effect = [second]
            analyzer.run_analysis()
            self.assertEqual(analyze.call_count, 1)
            chunks[0]['segments'] = [{'text': 'cambio'}]
            with open(path, 'w') as stream:
                json.dump(chunks, stream)
            analyze.reset_mock()
            analyze.side_effect = [decision, second]
            analyzer.run_analysis()
            self.assertEqual(analyze.call_count, 2)

    def test_transcript_reused_only_for_same_video_and_model(self):
        video = os.path.join(self.temp.name, 'video.mp4')
        transcript_path = os.path.join(self.temp.name, 'transcript.json')
        with open(video, 'wb') as stream:
            stream.write(b'video')
        with patch.object(transcriber, 'VIDEO_FILE', video), \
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
        self.assertEqual(analyzer.merge_segments(segments),
                         [{'start': 0, 'end': 20}, {'start': 30, 'end': 40}])

    def test_temp_files_removed_on_render_failure(self):
        temp_dir = os.path.join(self.temp.name, 'segments')
        with patch.object(ffmpeg_tools, 'TEMP_DIR', temp_dir), \
             patch.object(ffmpeg_tools, 'validate_segments', return_value=[{'start': 0, 'end': 1}]), \
             patch.object(ffmpeg_tools, 'extract_all_segments', side_effect=RuntimeError('ffmpeg')):
            with self.assertRaises(RuntimeError):
                ffmpeg_tools.render_final_video()
        self.assertFalse(os.path.exists(temp_dir))


if __name__ == '__main__':
    unittest.main()
