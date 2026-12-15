"""Original graphic scenes + local synthetic narration. No external footage."""
import shutil,subprocess,tempfile,textwrap
from pathlib import Path
from PIL import Image, ImageDraw
from caption_fonts import caption_font, caption_layout, draw_caption, measure_caption
from voices import default_voice_for, validate_voice, synthesize


def spoken_text(scene):
    return scene.get('spoken_text','').strip() or scene['narration']

def validate_scenes(doc):
    if not isinstance(doc,dict) or doc.get('status') not in ('FICTION','VERIFIED','REPORTED'): raise ValueError('Choose FICTION, VERIFIED, or REPORTED')
    if not isinstance(doc.get('title'),str) or not 1<=len(doc['title'].strip())<=160: raise ValueError('Title required (max 160 characters)')
    validate_voice(doc.get('voice',default_voice_for(doc.get('language'))),doc.get('speed',1.0))
    if 'target_seconds' in doc and (type(doc['target_seconds'])!=int or doc['target_seconds'] not in (30,60,90,120,180)):raise ValueError('Invalid target duration')
    scenes=doc.get('scenes')
    if not isinstance(scenes,list) or not 1<=len(scenes)<=24: raise ValueError('Provide 1–24 scenes')
    for s in scenes:
        if not isinstance(s,dict): raise ValueError('Invalid scene')
        for key,n in [('headline',80),('narration',250)]:
            value=s.get(key)
            if not isinstance(value,str) or '\x00' in value or not 1<=len(value.strip())<=n:
                raise ValueError(key+' required; maximum '+str(n)+' characters')
        if 'spoken_text' in s:
            value=s['spoken_text']
            if not isinstance(value,str) or '\x00' in value or len(value)>500:
                raise ValueError('Spoken text must be plain text up to 500 characters')
    return scenes

def run(args):
    subprocess.run([str(x) for x in args],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=180)

def font(size,bold=False,text=''):
    return caption_font(text,size,bold=bold)

def wrap(draw,txt,f,width,**layout):
    lines=[]; line=''
    for word in txt.split():
        if measure_caption(draw,word,f,**layout)>width: raise ValueError('Caption contains an overly long word')
        candidate=(line+' '+word).strip()
        if line and measure_caption(draw,candidate,f,**layout)>width: lines.append(line); line=word
        else: line=candidate
    if line: lines.append(line)
    return lines

def srt_time(seconds):
    ms=round(seconds*1000)
    h,ms=divmod(ms,3600000);m,ms=divmod(ms,60000);s,ms=divmod(ms,1000)
    return f'{h:02d}:{m:02d}:{s:02d},{ms:03d}'

def render_video(doc,output):
    output=Path(output)
    scenes=validate_scenes(doc)
    if not all(shutil.which(x) for x in ('ffmpeg','ffprobe')): raise ValueError('Install FFmpeg and ffprobe first')
    with tempfile.TemporaryDirectory() as directory:
        tmp=Path(directory); parts=[]; cues=[]; elapsed=0
        for i,s in enumerate(scenes):
            im=Image.new('RGB',(720,1280)); d=ImageDraw.Draw(im)
            for y in range(1280): d.line((0,y,720,y),fill=(10+y//110,17+y//95,28+y//55))
            c=['#55e8c5','#f4bc74','#b5a0ff'][i%3]
            d.text((42,50),'STORYHUNTER  /  '+doc['status'],font=font(24,True),fill=c)
            d.text((42,104),f'CHAPTER {i+1:02d} / {len(scenes):02d}',font=font(21),fill='#9eafc2')
            for r in (235,192,145,98): d.ellipse((360-r,420-r,360+r,420+r),outline='#28455d',width=3)
            d.text((360,420),f'{i+1:02d}',anchor='mm',font=font(132,True),fill=c)
            y=708
            headline=s['headline']
            headline_font=font(48,True,headline)
            headline_layout=caption_layout(headline)
            for line in wrap(d,headline,headline_font,636,**headline_layout):
                draw_caption(im,d,(42,y),line,headline_font,fill='#f8fafc',**headline_layout)
                y+=64 if headline_layout else 56
            y+=24
            caption=s['narration']
            narration_font=font(28,text=caption)
            narration_layout=caption_layout(caption)
            for line in wrap(d,caption,narration_font,636,**narration_layout):
                draw_caption(im,d,(42,y),line,narration_font,fill='#cbd5e1',**narration_layout)
                y+=42 if narration_layout else 36
            if y>1200: raise ValueError('Caption too long; shorten the scene')
            d.rectangle((42,1232,678,1238),fill='#334155'); d.rectangle((42,1232,42+int(636*(i+1)/len(scenes)),1238),fill=c)
            png=tmp/f'{i}.png'; wav=tmp/f'{i}.wav'; mp4=tmp/f'{i}.mp4'
            im.save(png)
            if i==0:im.save(output.with_suffix('.png'))
            synthesize(spoken_text(s),wav,doc.get('voice',default_voice_for(doc.get('language'))),doc.get('speed',1.0))
            duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','default=noprint_wrappers=1:nokey=1',str(wav)],timeout=30))+0.5
            run(['ffmpeg','-y','-loop','1','-framerate','24','-i',png,'-i',wav,'-af','apad','-t',str(duration),'-c:v','libx264','-threads','2','-preset','veryfast','-pix_fmt','yuv420p','-c:a','aac','-ar','48000','-ac','1',mp4])
            actual=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','default=noprint_wrappers=1:nokey=1',str(mp4)],timeout=30))
            cues.append(f'{i+1}\n{srt_time(elapsed)} --> {srt_time(elapsed+actual)}\n{s["narration"]}\n')
            elapsed+=actual
            parts.append(mp4)
        manifest=tmp/'concat.txt'; manifest.write_text(''.join("file '"+p.name+"'\n" for p in parts))
        run(['ffmpeg','-y','-f','concat','-safe','1','-i',manifest,'-c','copy','-movflags','+faststart',output])
        output.with_suffix('.srt').write_text('\n'.join(cues),encoding='utf-8')
    return elapsed
