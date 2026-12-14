import shutil
import tempfile
import unittest
import wave
from pathlib import Path
from voices import catalogue, validate_voice, synthesize, DEFAULT_VOICE

class VoiceTests(unittest.TestCase):
    def test_catalogue(self):
        ids=[v['id'] for v in catalogue()]
        self.assertIn(DEFAULT_VOICE,ids)
        self.assertIn('kokoro:hm_omega',ids)
        self.assertEqual(len(ids),len(set(ids)))
    def test_validation(self):
        self.assertEqual(validate_voice('kokoro:am_adam',0.9),('kokoro:am_adam',0.9))
        for voice,speed in [('bad',1),('espeak:hi',float('nan')),('espeak:hi',True),('espeak:hi',2)]:
            with self.assertRaises(ValueError): validate_voice(voice,speed)
    @unittest.skipUnless(shutil.which('espeak') or shutil.which('espeak-ng'),'eSpeak not installed')
    def test_basic_wav(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'sample.wav'
            synthesize('A story begins.',p,DEFAULT_VOICE,1.0)
            with wave.open(str(p)) as w:self.assertGreater(w.getnframes(),0)
