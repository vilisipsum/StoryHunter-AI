import unittest
from editorial import preferences,engagement,momentum,local_review
from video import srt_time
class EditorialTests(unittest.TestCase):
    def test_presets(self):
        self.assertEqual(preferences({'seconds':180,'language':'hinglish'})['seconds'],180)
        for value in [True,31,'60']:
            with self.assertRaises(ValueError):preferences({'seconds':value})
    def test_momentum(self):
        self.assertEqual(momentum({'points':20},{'points':10},3600),10)
        self.assertIsNone(momentum({'points':20},{'points':10},30))
        self.assertIsNone(momentum({'points':20},{'replies':10},3600))
        self.assertIsNone(engagement({}))
    def test_srt(self):
        self.assertEqual(srt_time(3661.125),'01:01:01,125')
    def test_local_review(self):
        d={'status':'REPORTED','scenes':[{'headline':'Hook','narration':'A short story'}],'target_seconds':60}
        self.assertEqual(local_review(d)['words'],3)
        self.assertGreaterEqual(len(local_review(d)['warnings']),2)
