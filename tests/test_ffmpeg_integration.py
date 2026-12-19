"""Prueba real de muchos cortes: duración, pistas y marcas de tiempo."""
import os
import random
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import av
import numpy as np
from faster_whisper.audio import decode_audio

from modules import ffmpeg_tools


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCAL_FFMPEG = os.path.join(ROOT, '.venv', 'ffmpeg', 'ffmpeg.exe')
FFMPEG_DIR = os.path.dirname(LOCAL_FFMPEG) if os.path.isfile(LOCAL_FFMPEG) else None
HAS_FFMPEG = bool(FFMPEG_DIR or shutil.which('ffmpeg'))


@unittest.skipUnless(HAS_FFMPEG, 'FFmpeg no está disponible')
class FFmpegIntegrationTests(unittest.TestCase):
    def test_many_short_cuts_keep_duration_and_decodable_tracks(self):
        env = os.environ.copy()
        if FFMPEG_DIR:
            env['PATH'] = FFMPEG_DIR + os.pathsep + env.get('PATH', '')
        with tempfile.TemporaryDirectory() as root:
            source = os.path.join(root, 'source.mp4')
            output = os.path.join(root, 'result.mp4')
            result = subprocess.run([
                LOCAL_FFMPEG if FFMPEG_DIR else shutil.which('ffmpeg'),
                '-v', 'error', '-y', '-f', 'lavfi', '-i',
                'testsrc2=size=128x72:rate=60:duration=45', '-f', 'lavfi', '-i',
                'anoisesrc=color=white:amplitude=0.1:sample_rate=48000:duration=45:seed=17', '-c:v', 'libx264',
                '-preset', 'ultrafast', '-c:a', 'aac', '-shortest', source
            ], capture_output=True, text=True, env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            rng = random.Random(43)
            segments = []
            start = 0.0
            for _ in range(50):
                length = round(rng.uniform(0.35, 0.85), 3)
                segments.append({'start': start, 'end': start + length})
                start += length + 0.12
            expected = sum(s['end'] - s['start'] for s in segments)
            warnings = []
            actual_run = ffmpeg_tools.run_command
            def capture_merge(command, total_duration=None):
                result = actual_run(command, total_duration=total_duration)
                warnings.append(result.stderr)
                return result
            with patch.dict(os.environ, {'PATH': env['PATH']}), \
                 patch.object(ffmpeg_tools, 'VIDEO_FILE', source), \
                 patch.object(ffmpeg_tools, 'OUTPUT_VIDEO', output), \
                 patch.object(ffmpeg_tools, 'TEMP_DIR', os.path.join(root, 'segments')), \
                 patch.object(ffmpeg_tools, 'EXPORTACION_VIDEO', 'cpu'), \
                 patch.object(ffmpeg_tools, 'EXPORTACIONES_SIMULTANEAS', 4), \
                 patch.object(ffmpeg_tools, 'video_encoder_args', return_value=[
                     '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '23']), \
                 patch.object(ffmpeg_tools, 'run_command', side_effect=capture_merge), \
                 patch.object(ffmpeg_tools, 'validate_segments', return_value=segments):
                ffmpeg_tools.render_final_video()
            self.assertTrue(warnings)
            self.assertNotIn('non-monotonic', warnings[0].lower())
            with av.open(output) as container:
                self.assertLess(abs(container.duration / 1e6 - expected), 0.1)
                streams = {s.type: s for s in container.streams}
                self.assertIn('video', streams)
                self.assertIn('audio', streams)
                lengths = [float(streams[k].duration * streams[k].time_base) for k in ('video', 'audio')]
                self.assertLess(abs(lengths[0] - lengths[1]), 0.1)
            for kind in ('video', 'audio'):
                with av.open(output) as container:
                    times = [float(frame.pts * frame.time_base)
                             for frame in container.decode(**{kind: 0}) if frame.pts is not None]
                self.assertTrue(times)
                self.assertTrue(all(a <= b for a, b in zip(times, times[1:])))
            # La señal aleatoria permite comprobar que el audio corresponde a
            # la posición original, también después de muchos empalmes.
            rate = 8000
            original_audio = decode_audio(source, sampling_rate=rate)
            result_audio = decode_audio(output, sampling_rate=rate)
            elapsed = 0.0
            for segment in segments:
                reference_index = round((segment['start'] + 0.12) * rate)
                output_index = round((elapsed + 0.12) * rate)
                ref = original_audio[reference_index:reference_index + 800]
                window = result_audio[output_index - 400:output_index + 1200]
                self.assertEqual(len(ref), 800)
                self.assertEqual(len(window), 1600)
                offset = (int(np.argmax(np.correlate(window, ref, mode='valid'))) - 400) / rate
                self.assertLess(abs(offset), 0.03, f'Desplazamiento de audio: {offset:.3f}s')
                elapsed += segment['end'] - segment['start']

            def frame_near(path, timestamp):
                with av.open(path) as container:
                    container.seek(int(max(0, timestamp - 0.2) * av.time_base), backward=True)
                    best = None
                    for frame in container.decode(video=0):
                        if frame.pts is None:
                            continue
                        current = float(frame.pts * frame.time_base)
                        diff = abs(current - timestamp)
                        if best is None or diff < best[0]:
                            best = (diff, frame.reformat(format='gray').to_ndarray())
                        if current > timestamp + 0.05:
                            break
                    self.assertIsNotNone(best)
                    self.assertLess(best[0], 0.04)
                    return best[1].astype(np.float32)

            elapsed = 0.0
            for index, segment in enumerate(segments):
                if index % 5 == 0:
                    original = frame_near(source, segment['start'] + 0.15)
                    rendered = frame_near(output, elapsed + 0.15)
                    self.assertLess(float(np.mean(np.abs(original - rendered))), 15,
                                    f'Imagen distinta en el corte {index}')
                elapsed += segment['end'] - segment['start']


if __name__ == '__main__':
    unittest.main()
