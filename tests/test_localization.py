import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw

from caption_fonts import (
    caption_font, caption_layout, contains_devanagari,
    devanagari_font_path, draw_caption, measure_caption,
)
from video import render_video, spoken_text, validate_scenes
from voices import DEFAULT_VOICE, _chunk_hindi, default_voice_for


class LocalizationTests(unittest.TestCase):
    def test_default_by_language(self):
        for installed,expected in ((True,'kokoro:hf_alpha'),(False,'espeak:hi')):
            with patch('voices.installed',return_value=installed):
                self.assertEqual(default_voice_for('hi'),expected)
                self.assertEqual(default_voice_for('hinglish'),expected)
                self.assertEqual(default_voice_for('en'),DEFAULT_VOICE)

    def test_independent_spoken_text(self):
        scene={'headline':'Kitaab','narration':'Kitaab kal ki hai.','spoken_text':' किताब कल की है। '}
        doc={'title':'Test','status':'FICTION','language':'hinglish','scenes':[scene]}
        self.assertEqual(spoken_text(scene),'किताब कल की है।')
        self.assertEqual(spoken_text({**scene,'spoken_text':' '}),scene['narration'])
        self.assertEqual(validate_scenes(doc),[scene])
        for bad in ('a'*501,chr(0)+'bad',None):
            with self.assertRaisesRegex(ValueError,'Spoken text'):
                validate_scenes({**doc,'scenes':[{**scene,'spoken_text':bad}]})

    def test_hindi_chunking(self):
        text='किताब पहली थी। दूसरी भी थी।'
        self.assertEqual(_chunk_hindi(text),'किताब पहली थी।\nदूसरी भी थी।')
        self.assertTrue(all(len(line)<=160 for line in _chunk_hindi('किताब '*100).splitlines()))

    def test_bundled_font_provenance_and_glyphs(self):
        self.assertEqual(hashlib.sha256(devanagari_font_path().read_bytes()).hexdigest(),
                         '14ec4af41f27482216d1c2229f417ff9b1425e1babb014e57d1d40d03229853e')
        self.assertTrue(contains_devanagari('किताब test'))
        self.assertFalse(contains_devanagari('Kitaab test'))
        self.assertEqual(caption_layout('किताब'),{'language':'hi'})
        # Reproduce macOS wheels without Pillow Raqm. Check the actual
        # OpenType conjunct, not merely that a bitmap was emitted.
        with patch('caption_fonts.features.check_feature',return_value=False):
            glyph_fingerprints=[]
            for caption in ('क','म','श','Story: किताब और विज्ञान'):
                img=Image.new('RGB',(600,150))
                draw=ImageDraw.Draw(img)
                font=caption_font(caption,42,bold=True)
                draw_caption(img,draw,(20,30),caption,font,fill='#ffffff',**caption_layout(caption))
                self.assertIsNotNone(img.getbbox())
                self.assertGreater(measure_caption(draw,caption,font,**caption_layout(caption)),0)
                glyph_fingerprints.append(hashlib.sha256(img.tobytes()).hexdigest())
            self.assertEqual(len(set(glyph_fingerprints)),4)
            self.assertEqual(len(list(font._glyphs('क्ष'))),1)

    def test_basic_renderer_keeps_hinglish_captions_and_speaks_override(self):
        scene={'headline':'Dekhiye','narration':'Kitaab kal ki hai.','spoken_text':'किताब कल की है।'}
        draft={'title':'Test','status':'FICTION','language':'hinglish','voice':'espeak:hi','scenes':[scene]}
        with tempfile.TemporaryDirectory() as folder:
            output=Path(folder)/'example.mp4'
            with patch('video.shutil.which',return_value='/usr/bin/example'), \
                 patch('video.subprocess.check_output',return_value=b'2.5'), \
                 patch('video.run'), patch('video.synthesize') as synth:
                self.assertEqual(render_video(draft,output),2.5)
            self.assertEqual(synth.call_args.args[0],scene['spoken_text'])
            self.assertEqual(synth.call_args.args[2],'espeak:hi')
            srt=output.with_suffix('.srt').read_text()
            self.assertIn(scene['narration'],srt)
            self.assertNotIn(scene['spoken_text'],srt)


if __name__=='__main__':
    unittest.main()
