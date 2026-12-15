import shutil
import tempfile
import unittest
import wave
from unittest.mock import patch
from pathlib import Path
from voices import catalogue, validate_voice, synthesize, BASIC_VOICE, DEFAULT_VOICE, preferred_voice

class VoiceTests(unittest.TestCase):
    def test_catalogue(self):
        ids=[v['id'] for v in catalogue()]
        self.assertIn(DEFAULT_VOICE,ids)
        self.assertIn('kokoro:hm_omega',ids)
        self.assertEqual(len(ids),len(set(ids)))
    def test_default_prefers_neural(self):
        self.assertEqual(preferred_voice(True),'kokoro:am_adam')
        self.assertEqual(preferred_voice(False),'espeak:en-us')
    def test_no_interactive_install_when_english_model_missing(self):
        with patch('voices.installed',return_value=True), patch('voices.importlib.util.find_spec',return_value=None):
            with self.assertRaisesRegex(ValueError,'setup_voices.sh'):
                synthesize('A story begins.',Path('unused.wav'),'kokoro:am_adam')
    def test_validation(self):
        self.assertEqual(validate_voice('kokoro:am_adam',0.9),('kokoro:am_adam',0.9))
        for voice,speed in [('bad',1),('espeak:hi',float('nan')),('espeak:hi',True),('espeak:hi',2)]:
            with self.assertRaises(ValueError): validate_voice(voice,speed)
    @unittest.skipUnless(shutil.which('espeak') or shutil.which('espeak-ng'),'eSpeak not installed')
    def test_basic_wav(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'sample.wav'
            synthesize('A story begins.',p,BASIC_VOICE,1.0)
            with wave.open(str(p)) as w:self.assertGreater(w.getnframes(),0)
