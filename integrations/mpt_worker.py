"""Trusted local worker; run in the isolated upstream environment."""
import json,os,sys,uuid,shutil
from pathlib import Path

def main():
    engine,manifest,output=map(lambda s:Path(s).resolve(),sys.argv[1:4])
    job=json.loads(manifest.read_text(encoding='utf-8'))
    sys.path.insert(0,str(engine))
    os.chdir(engine)
    from app.config import config
    config.app.update({'upload_post_enabled':False,'upload_post_auto_upload':False,
                       'upload_post_api_key':'','subtitle_provider':''})
    source=job['source']
    if source not in ('pexels','pixabay'):raise ValueError('Unsupported media provider')
    key=os.environ.get('STORYHUNTER_'+source.upper()+'_KEY','').strip()
    if not key:raise ValueError('Configure stock provider API key')
    config.app[source+'_api_keys']=[key]
    from app.models.schema import VideoParams,VideoAspect,VideoConcatMode
    from app.services import task
    from app.utils import utils
    task_id=str(uuid.uuid4())
    task_dir=Path(utils.task_dir(task_id))
    task_dir.mkdir(parents=True,exist_ok=True)
    audio=task_dir/'storyhunter.wav'
    shutil.copyfile(job['audio'],audio)
    params=VideoParams(video_subject=job['title'],video_script=job['script'],
        video_terms=job['terms'],video_source=source,video_aspect=VideoAspect.portrait,
        video_count=1,video_concat_mode=VideoConcatMode.sequential,
        match_materials_to_script=True,video_clip_duration=5,
        custom_audio_file=str(audio),voice_volume=1.0,bgm_type='',bgm_volume=0.0,
        subtitle_enabled=False,n_threads=2)
    result=task.start(task_id,params,stop_at='video')
    if not isinstance(result,dict) or not result.get('videos'):raise RuntimeError('No completed video')
    if result.get('cross_post_state'):raise RuntimeError('Unexpected publication state')
    rendered=Path(result['videos'][0]).resolve()
    if not rendered.is_relative_to(task_dir.resolve()) or not rendered.is_file():raise RuntimeError('Unexpected output path')
    shutil.copyfile(rendered,output)
    output.with_suffix('.materials.json').write_text(json.dumps({
        'provider':source,'task_id':task_id,'search_terms':job['terms'],
        'note':'Stock footage is illustrative, not evidence. Check upstream material records and applicable licenses.'
    },ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':main()
