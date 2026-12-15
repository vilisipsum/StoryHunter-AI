import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import wave

import app as studio
import cinema


class CinemaWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        for change in (patch.object(studio,'DATA',self.root),
                       patch.object(studio,'DB',self.root/'test.sqlite3')):
            change.start()
            self.addCleanup(change.stop)
        studio.init_db()
        self.client=studio.app.test_client()
        self.headers={'Authorization':'Bearer '+studio.TOKEN}
        self.agent={'Authorization':'Bearer '+studio.AGENT_TOKEN}

    def preview(self):
        rows=self.client.get('/api/state',headers=self.headers).json['stories']
        return next(s['cinema'] for s in rows if s['id']=='demo')

    def test_failed_review_keeps_exact_preview_and_retries_without_rendering(self):
        def render(draft,path,source,root):
            path.write_bytes(b'local example MP4')
            path.with_suffix('.srt').write_text('fixture captions')
            path.with_suffix('.storyboard.json').write_text('[{"scene":1}]')
            return [],4.0

        good=dict(mechanical_issues=[],duration=4.0,mode='mechanical',decision='unchecked')
        approved=dict(good,decision='pass',mode='vision',findings=['Relevant footage.'])
        with patch.object(studio,'render_stock',side_effect=render) as renderer, \
             patch.object(studio,'inspect_video',return_value=good), \
             patch.object(studio,'review_video_frames',side_effect=(TimeoutError(),approved)) as vision, \
             patch.object(studio.app.logger,'exception'):
            studio.create_cinema_preview('demo','pexels',True,0)
            failed=self.preview()
            self.assertEqual(failed['review']['vision_status'],'failed')
            path='/api/stories/demo/cinema/'+failed['id']
            before=self.client.get(path+'/video',headers=self.headers)
            self.assertEqual(before.status_code,200)
            self.assertEqual(before.data,b'local example MP4')
            self.assertEqual(len(list(self.root.glob('*.srt'))),1)
            with patch.object(studio,'cinema_settings',return_value={'vision':True}), \
                 patch.object(studio,'enqueue',side_effect=lambda kind,sid,fn,*args: (fn(*args),'job')[1]):
                bad=self.client.post(path+'/ai-review',json={'confirmed':False,'revision':0},headers=self.headers)
                self.assertEqual(bad.status_code,400)
                queued=self.client.post(path+'/ai-review',json={'confirmed':True,'revision':0},headers=self.headers)
                self.assertEqual(queued.status_code,202)
            self.assertEqual(renderer.call_count,1)
            self.assertEqual(vision.call_count,2)
            self.assertEqual(self.preview()['review']['vision_status'],'complete')
            self.assertEqual(self.client.post(path+'/deliver',json={'confirmed':True,'revision':0},headers=self.agent).status_code,403)
            self.assertEqual(self.client.post('/api/stories/demo/approve',json={'confirmed':True,'revision':0},headers=self.headers).status_code,200)
            self.assertEqual(self.client.post(path+'/deliver',json={'confirmed':True,'revision':0},headers=self.headers).status_code,200)
            after=self.client.get('/api/stories/demo/video',headers=self.headers)
            self.assertEqual(hashlib.sha256(before.data).digest(),hashlib.sha256(after.data).digest())
            before.close()
            after.close()

    def test_missing_subtitle_filter_blocks_before_enqueue(self):
        cfg={'installed':True,'sources':{'pexels':True},'vision':True,'subtitle_filter':False}
        with patch.object(studio,'cinema_settings',return_value=cfg),patch.object(studio,'enqueue') as enqueue:
            res=self.client.post('/api/stories/demo/cinema',json={'source':'pexels','confirmed':True,'revision':0},headers=self.headers)
            self.assertEqual(res.status_code,400)
            self.assertIn('libass',res.json['error'])
            enqueue.assert_not_called()

    def test_language_defaults_and_saved_voice_choices(self):
        state=self.client.get('/api/state',headers=self.headers).json
        draft=state['stories'][0]['draft']
        draft['language']='hi'
        first=self.client.put('/api/stories/demo/draft',json={'draft':draft,'revision':0},headers=self.headers)
        self.assertEqual(first.status_code,200)
        state=self.client.get('/api/state',headers=self.headers).json
        self.assertEqual(state['stories'][0]['draft']['voice'],state['settings']['default_voices']['hi'])
        draft['voice']='kokoro:af_heart'
        second=self.client.put('/api/stories/demo/draft',json={'draft':draft,'revision':1},headers=self.headers)
        self.assertEqual(second.status_code,200)
        draft.pop('voice');draft['language']='hinglish'
        third=self.client.put('/api/stories/demo/draft',json={'draft':draft,'revision':2},headers=self.headers)
        self.assertEqual(third.status_code,200)
        self.assertEqual(self.client.get('/api/state',headers=self.headers).json['stories'][0]['draft']['voice'],'kokoro:af_heart')


class TimelineAndEditorTests(unittest.TestCase):
    def test_vision_prioritizes_opening_and_transitions(self):
        plan=[dict(scene=i+1,start=3*i,end=3*(i+1)) for i in range(18)]
        times=dict(cinema.review_frames(plan,54))
        self.assertEqual(times[.2],'opening hook')
        self.assertEqual(times[1.7],'opening hook')
        self.assertTrue(any('before cut' in label for label in times.values()))
        self.assertTrue(any('after cut' in label for label in times.values()))
        self.assertLessEqual(len(times),cinema.MAX_REVIEW_FRAMES)

    @unittest.skipUnless(shutil.which('ffmpeg'),'FFmpeg not installed')
    def test_voice_overrides_keep_visible_captions_and_frame_exact_audio(self):
        draft={'status':'FICTION','title':'Test','language':'hinglish',
               'scenes':[{'headline':'A','narration':'Kal milte hain.','spoken_text':'कल मिलते हैं।'},
                         {'headline':'B','narration':'Phir kya hua?'}]}
        def synth(text,path,voice,speed):
            with wave.open(str(path),'wb') as w:
                w.setnchannels(1);w.setsampwidth(2);w.setframerate(24000)
                w.writeframes(b'\0\0'*1161)
        with tempfile.TemporaryDirectory() as d,patch.object(cinema,'synthesize',side_effect=synth) as tts:
            plan,audio,captions,expected=cinema.prepare_audio(draft,Path(d))
            rendered=captions.read_text(encoding='utf-8')
            self.assertIn('Kal milte hain.',rendered)
            self.assertNotIn('कल मिलते हैं।',rendered)
            self.assertEqual(tts.call_args_list[0].args[0],'कल मिलते हैं।')
            self.assertEqual(plan[0]['end_frame'],plan[1]['start_frame'])
            with wave.open(str(audio),'rb') as w:
                self.assertEqual(w.getnframes(),plan[-1]['end_frame']*cinema.SAMPLES_PER_FRAME)
            self.assertEqual(expected,plan[-1]['end_frame']/30)

    @unittest.skipUnless(shutil.which('node'),'Node not installed')
    def test_voice_selector_does_not_reset_on_polling(self):
        js="""
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const file=fs.readFileSync('static/studio.js','utf8');
const code=file.slice(file.indexOf('function defaultVoiceFor('),file.indexOf("$('voice').onchange"));
const voices=['kokoro:am_adam','kokoro:af_heart','kokoro:hf_alpha'].map(id=>({id,installed:true}));
const select={value:'kokoro:af_heart',dataset:{signature:JSON.stringify(voices.map(v=>[v.id,v.installed]))},options:voices.map(v=>({value:v.id}))};
const state={settings:{default_voice:'kokoro:am_adam',default_voices:{hi:'kokoro:hf_alpha'},voices}};
const context=vm.createContext({$:id=>id==='voice'?select:{value:'hi'},state});
vm.runInContext(code+"\\nsyncVoices();",context);
assert.equal(select.value,'kokoro:af_heart');
vm.runInContext("syncVoices(defaultVoiceFor('hi'));syncVoices();",context);
assert.equal(select.value,'kokoro:hf_alpha');
"""
        subprocess.run(['node','-e',js],check=True,timeout=10,
                       cwd=Path(__file__).resolve().parents[1])
