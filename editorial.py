"""Validated editorial presets, trend metrics and advisory quality checks."""
import math
import re
STYLES={
    'documentary':'Evidence-led documentary, vivid concrete details, no invented dialogue.',
    'mystery':'Curiosity-driven mystery, reveal evidence progressively, resolve honestly.',
    'human':'Human drama, empathy and nuanced consequences; avoid sensational allegations.',
    'horror':'Atmospheric suspense; distinguish original fiction from factual reporting.',
    'science':'Accessible science explanation, mechanism, limitations and real-world stakes.'
}
LANGUAGES={'en':'English','hi':'Hindi in Devanagari','hinglish':'Hinglish in Latin script'}
DURATIONS=(30,60,90,120,180)
def preferences(d):
    seconds=d.get('seconds',60)
    style=d.get('style','documentary')
    language=d.get('language','en')
    if type(seconds)!=int or seconds not in DURATIONS: raise ValueError('Choose a duration from 30, 60, 90, 120 or 180 seconds')
    if not isinstance(style,str) or style not in STYLES: raise ValueError('Unknown storytelling style')
    if not isinstance(language,str) or language not in LANGUAGES: raise ValueError('Unknown language')
    return {'seconds':seconds,'style':style,'language':language}
def engagement(metrics):
    vals=[v for v in metrics.values() if type(v)==int and v>=0]
    return min(100,round(20*math.log10(1+sum(vals)))) if vals else None
def momentum(current,previous,elapsed):
    if previous is None or elapsed<60:return None
    keys=current.keys() & previous.keys()
    if not keys:return None
    return round(sum(current[k]-previous[k] for k in keys)*3600/elapsed,1)
def local_review(draft):
    scenes=draft.get('scenes',[])
    words=sum(len(re.findall(r'\S+',s['narration'])) for s in scenes)
    seconds=round(words*60/(155*draft.get('speed',1)),1)
    target=draft.get('target_seconds')
    warnings=[]
    if target and abs(seconds-target)>target*.25:warnings.append('Estimated narration differs from requested duration by more than 25%.')
    if draft.get('status')!='FICTION' and not draft.get('sources'):warnings.append('No source URLs in draft; verify claims and adaptation rights before approval.')
    if len(scenes)==1:warnings.append('Single scene: consider stronger narrative progression.')
    if len({s['headline'].strip().casefold() for s in scenes})<len(scenes):warnings.append('Repeated scene headlines.')
    return {'words':words,'estimated_seconds':seconds,'warnings':warnings,'note':'Mechanical checks only; not factual verification or a viral prediction.'}
