import unittest
from cinema import storyboard,srt_time
class CinemaTests(unittest.TestCase):
    def test_storyboard(self):
        d={'title':'Test','status':'FICTION','scenes':[{'headline':'First','narration':'One','visual':'night library'},{'headline':'Second','narration':'Two','visual':'old book','search_term':'paper pages'}]}
        result=storyboard(d)
        self.assertEqual([s['scene'] for s in result],[1,2])
        self.assertEqual([s['search_term'] for s in result],['night library','paper pages'])
    def test_time(self):
        self.assertEqual(srt_time(61.25),'00:01:01,250')
