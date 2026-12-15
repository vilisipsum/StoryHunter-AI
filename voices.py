"""Local TTS with an explicit voice catalogue; no paid network TTS."""
import importlib.util
import math
import re
import shutil
import subprocess
import threading
import wave
from pathlib import Path

BASIC_VOICE = 'espeak:en-us'
NEURAL_VOICE = 'kokoro:am_adam'
HINDI_BASIC_VOICE = 'espeak:hi'
HINDI_NEURAL_VOICE = 'kokoro:hf_alpha'

def preferred_voice(neural_installed):
    return NEURAL_VOICE if neural_installed else BASIC_VOICE

DEFAULT_VOICE = preferred_voice(importlib.util.find_spec('kokoro') is not None)
VOICES = {
    'espeak:en-us': ('eSpeak US', 'English (US)', 'espeak', 'en-us'),
    'espeak:en-gb': ('eSpeak UK', 'English (UK)', 'espeak', 'en-gb'),
    'espeak:hi': ('eSpeak Hindi', 'Hindi', 'espeak', 'hi'),
    'kokoro:af_heart': ('Heart', 'English (US), feminine', 'kokoro', 'af_heart'),
    'kokoro:af_bella': ('Bella', 'English (US), feminine', 'kokoro', 'af_bella'),
    'kokoro:af_nicole': ('Nicole', 'English (US), feminine', 'kokoro', 'af_nicole'),
    'kokoro:am_adam': ('Adam', 'English (US), masculine', 'kokoro', 'am_adam'),
    'kokoro:am_michael': ('Michael', 'English (US), masculine', 'kokoro', 'am_michael'),
    'kokoro:am_fenrir': ('Fenrir', 'English (US), masculine', 'kokoro', 'am_fenrir'),
    'kokoro:bf_emma': ('Emma', 'English (UK), feminine', 'kokoro', 'bf_emma'),
    'kokoro:bm_george': ('George', 'English (UK), masculine', 'kokoro', 'bm_george'),
    'kokoro:bm_lewis': ('Lewis', 'English (UK), masculine', 'kokoro', 'bm_lewis'),
    'kokoro:hf_alpha': ('Alpha', 'Hindi, feminine', 'kokoro', 'hf_alpha'),
    'kokoro:hf_beta': ('Beta', 'Hindi, feminine', 'kokoro', 'hf_beta'),
    'kokoro:hm_omega': ('Omega', 'Hindi, masculine', 'kokoro', 'hm_omega'),
    'kokoro:hm_psi': ('Psi', 'Hindi, masculine', 'kokoro', 'hm_psi'),
}
_LOCK=threading.Lock()
_PIPELINES={}

def installed(engine):
    if engine=='espeak':
        return bool(shutil.which('espeak') or shutil.which('espeak-ng'))
    return importlib.util.find_spec('kokoro') is not None

def default_voice_for(language):
    if language in ('hi','hinglish'):
        return HINDI_NEURAL_VOICE if installed('kokoro') else HINDI_BASIC_VOICE
    return DEFAULT_VOICE


def _chunk_hindi(text, limit=160):
    # Kokoro's non-English phonemizer does not chunk automatically.
    chunks=[]
    for sentence in re.split(r'\n+|(?<=[.!?।॥])\s+',text.strip()):
        words=sentence.split()
        line=''
        for word in words:
            candidate=f'{line} {word}' if line else word
            if len(word)>limit:
                raise ValueError('Hindi narration has a word that is too long; add spaces or punctuation')
            if len(candidate)>limit:
                chunks.append(line)
                line=word
            else:
                line=candidate
        if line:
            chunks.append(line)
    return '\n'.join(chunks)


def catalogue():
    return [{'id':k,'name':v[0],'language':v[1],'engine':v[2],
             'installed':installed(v[2]),'cost':'local / no per-character fee'}
            for k,v in VOICES.items()]

def validate_voice(voice=DEFAULT_VOICE,speed=1.0):
    if not isinstance(voice,str) or voice not in VOICES:
        raise ValueError('Unknown voice ID')
    if type(speed) not in (int,float) or not math.isfinite(speed) or not 0.7<=speed<=1.3:
        raise ValueError('Voice speed must be between 0.7 and 1.3')
    return voice,float(speed)

def synthesize(text,output,voice=DEFAULT_VOICE,speed=1.0):
    voice,speed=validate_voice(voice,speed)
    if not isinstance(text,str) or not 1<=len(text.strip())<=1000 or '\x00' in text:
        raise ValueError('Narration must contain 1–1000 characters')
    output=Path(output)
    _,_,engine,model=VOICES[voice]
    if not installed(engine):
        raise ValueError('Install the selected voice engine; see README. No silent fallback.')
    if engine=='espeak':
        cmd=shutil.which('espeak') or shutil.which('espeak-ng')
        subprocess.run([cmd,'-v',model,'-s',str(round(155*speed)),'-w',str(output),'--stdin'],
                       input=text.encode('utf-8'),check=True,capture_output=True,timeout=60)
    else:
        # Check before importing Kokoro: its English pipeline otherwise tries an
        # interactive spaCy install from inside the web request or render job.
        lang=model[0]
        if lang in ('a','b') and importlib.util.find_spec('en_core_web_sm') is None:
            raise ValueError('Set up Kokoro English narration first: bash scripts/setup_voices.sh')
        if lang=='h':
            text=_chunk_hindi(text)
        import numpy as np
        from kokoro import KPipeline
        with _LOCK:
            if lang not in _PIPELINES:
                _PIPELINES[lang]=KPipeline(lang_code=lang,repo_id='hexgrad/Kokoro-82M',device='cpu')
            chunks=[]
            for result in _PIPELINES[lang](text,voice=model,speed=speed,split_pattern=r'\n+'):
                _,_,audio=result
                if audio is not None:
                    chunks.append(np.asarray(audio.detach().cpu().numpy(),dtype=np.float32).reshape(-1))
            if not chunks: raise ValueError('Neural voice produced no audio')
            samples=np.concatenate(chunks)
            if not samples.size or not np.isfinite(samples).all():
                raise ValueError('Invalid audio output')
            pcm=(np.clip(samples,-1,1)*32767).astype('<i2')
            with wave.open(str(output),'wb') as w:
                w.setnchannels(1);w.setsampwidth(2);w.setframerate(24000);w.writeframes(pcm.tobytes())
    with wave.open(str(output),'rb') as w:
        if not w.getnframes(): raise ValueError('Empty audio output')
