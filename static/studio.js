'use strict';
const $=id=>document.getElementById(id);
let token=sessionStorage.getItem('storyhunter-token')||'', state={stories:[],jobs:[],settings:{}}, selected='', loadedRevision=null, dirty=false, baseDraft={}, busy=false, narratorExplicit=false;
const titles={overview:'Overview',discover:'Discover stories',studio:'Story studio',jobs:'Agent activity',settings:'Settings'};
function el(tag,txt,cls){const e=document.createElement(tag);if(txt!==undefined)e.textContent=txt;if(cls)e.className=cls;return e;}
function notice(s){$('notice').textContent=s;}
function tab(name){document.querySelectorAll('.panel').forEach(e=>e.hidden=e.id!==name);document.querySelectorAll('[data-tab]').forEach(e=>e.classList.toggle('active',e.dataset.tab===name));$('page-title').textContent=titles[name];}
document.querySelectorAll('[data-tab],[data-go]').forEach(b=>b.onclick=()=>tab(b.dataset.tab||b.dataset.go));
async function api(path,method='GET',body){const r=await fetch('/api'+path,{method,headers:{Authorization:'Bearer '+token,...(body!==undefined?{'Content-Type':'application/json'}:{})},...(body!==undefined?{body:JSON.stringify(body)}:{})});if(!r.ok){let msg='Request failed ('+r.status+')';try{msg=(await r.json()).error||msg;}catch{}throw Error(msg);}return r.json();}
async function action(fn){try{await fn();}catch(e){notice(e.message);}}
function storyCard(s){const a=el('article',undefined,'story');const m=el('div',undefined,'story-meta');m.append(el('span',s.source,'pill'),el('span',s.signal===null?'No signal':s.signal+' signal','signal'));a.append(m,el('h3',s.title),el('small',s.momentum==null?'Momentum: needs two scans':'Momentum: '+(s.momentum>=0?'+':'')+s.momentum+' interactions/hour','trend'),el('small',s.video?'Video ready':s.approved?'Approved':s.draft?'Draft ready':s.research?'Research ready':'Unverified lead','muted'));const b=el('button','Open workspace →','secondary');b.onclick=()=>selectStory(s.id);a.append(b);return a;}
function lists(){const q=$('search').value.toLowerCase(),f=$('filter').value;const matches=state.stories.filter(s=>(f==='all'||s.source===f)&&s.title.toLowerCase().includes(q));if($('sort').value==='signal')matches.sort((a,b)=>(b.signal??-1)-(a.signal??-1));if($('sort').value==='momentum')matches.sort((a,b)=>(b.momentum??-Infinity)-(a.momentum??-Infinity));$('library').replaceChildren(...(matches.length?matches.map(storyCard):[el('p','No matching stories. Collect or import leads.','muted')]));$('recent').replaceChildren(...state.stories.slice(0,6).map(storyCard));}
function populate(){syncVoices();$('batch-run').disabled=!state.settings.ai;for(const [id,value] of Object.entries({'count-stories':state.stories.length,'count-drafts':state.stories.filter(x=>x.draft).length,'count-videos':state.stories.filter(x=>x.video).length,'count-jobs':state.jobs.filter(x=>['running','queued'].includes(x.status)).length}))$(id).textContent=value;
lists();const select=$('story-select');select.replaceChildren(el('option','Choose a story'));select.firstChild.value='';for(const s of state.stories){const o=el('option',s.title);o.value=s.id;select.append(o);}select.value=selected;
$('job-list').replaceChildren(...(state.jobs.length?state.jobs.map(j=>{const a=el('div',undefined,'job');a.append(el('strong',j.kind),el('span',j.status,j.status),el('p',j.detail));return a;}):[el('p','No jobs yet. Start a discovery scan or render the demo.')]));
$('config').replaceChildren();for(const [k,v] of Object.entries({'AI key':state.settings.ai?'Configured':'Not configured','Model':state.settings.model,'Video tools':state.settings.renderer?'Installed':'Missing FFmpeg or eSpeak'})){$('config').append(el('dt',k),el('dd',v));}
const s=state.stories.find(s=>s.id===selected);if(s){$('approval-status').textContent=s.approved?'Saved draft approved.':'Awaiting editorial approval.';$('render').disabled=!s.approved||dirty||!state.settings.renderer;$('download').hidden=!s.video||dirty;$('package').hidden=!s.video||dirty;$('approve').disabled=dirty||state.settings.role!=='editor';$('critique').disabled=dirty||!state.settings.ai||!s.draft;showReview(s);showCinema(s);if(!dirty&&loadedRevision!==s.revision)loadEditor(s);}
}
async function refresh(){if(busy||!token)return;busy=true;try{state=await api('/state');$('connection').textContent='Connected';populate();}catch(e){$('connection').textContent='Disconnected';notice(e.message);}finally{busy=false;}}
function addScene(data={}){const wrap=el('div',undefined,'scene');const h=el('div',undefined,'scene-head');const num=el('strong','Scene');const rm=el('button','Remove','secondary');rm.onclick=()=>{wrap.remove();markDirty();};h.append(num,rm);wrap.append(h);for(const [name,limit,tag] of [['headline',80,'input'],['narration',250,'textarea'],['spoken_text',500,'textarea'],['visual',1000,'textarea'],['search_term',140,'input']]){const l=el('label',name==='visual'?'Visual direction':name==='search_term'?'Stock search term':name==='spoken_text'?'Spoken text override (optional, e.g. Hindi pronunciation for Hinglish)':name[0].toUpperCase()+name.slice(1));const input=el(tag);input.dataset.field=name;input.maxLength=limit;input.value=data[name]||'';input.addEventListener('input',markDirty);l.append(input);wrap.append(l);}$('scenes').append(wrap);}
function markDirty(){dirty=true;showCinema(state.stories.find(x=>x.id===selected));$('render').disabled=true;$('approve').disabled=true;$('download').hidden=true;$('package').hidden=true;$('critique').disabled=true;$('approval-status').textContent='Unsaved changes. Save and review again.';$('preview-title').textContent=$('edit-title').value||'Story preview';}
function loadEditor(s){loadedRevision=s.revision;dirty=false;clearCinemaPlayer();$('cinema-confirm').checked=false;$('cinema-override').checked=false;showCinema(s);baseDraft=s.draft||{};narratorExplicit=Boolean(baseDraft.voice);syncVoices(baseDraft.voice||defaultVoiceFor(baseDraft.language||'en'));$('voice-speed').value=baseDraft.speed||1;$('voice-speed-label').textContent=Number($('voice-speed').value).toFixed(2)+'×';$('workspace').hidden=false;$('studio-empty').hidden=true;$('story-name').textContent=s.title;$('story-status').textContent=s.status;$('source-link').hidden=!s.url;if(s.url)$('source-link').href=s.url;$('dossier').textContent=s.research||'No research yet.';$('manual-notes').value=s.research||'';$('story-style').value=baseDraft.style||'documentary';$('story-language').value=baseDraft.language||'en';$('duration').value=baseDraft.target_seconds||60;$('alt-titles').value=Array.isArray(baseDraft.titles)?baseDraft.titles.join('\n'):'';$('pinned-comment').value=baseDraft.pinned_comment||'';$('draft-sources').value=Array.isArray(baseDraft.sources)?baseDraft.sources.join('\n'):'';showReview(s);$('edit-title').value=baseDraft.title||s.title;$('edit-status').value=baseDraft.status||(s.source==='Original fiction'?'FICTION':'REPORTED');$('description').value=baseDraft.description||'';$('tags').value=Array.isArray(baseDraft.tags)?baseDraft.tags.join(', '):'';$('thumbnail').value=baseDraft.thumbnail||'';$('scenes').replaceChildren();for(const scene of baseDraft.scenes||[{}])addScene(scene);$('preview-title').textContent=$('edit-title').value;$('approved').checked=false;$('approve').disabled=state.settings.role!=='editor';$('research').disabled=s.source==='Original fiction'||!state.settings.ai;$('draft').disabled=!s.research||!state.settings.ai;$('approval-status').textContent=s.approved?'Saved draft approved.':'Awaiting editorial approval.';$('render').disabled=!s.approved||!state.settings.renderer;$('download').hidden=!s.video;$('package').hidden=!s.video;$('story-pipeline').disabled=!state.settings.ai;$('critique').disabled=!s.draft||!state.settings.ai;}
function selectStory(id){if(dirty&&!confirm('Discard unsaved script changes?')){$('story-select').value=selected;return;}const s=state.stories.find(x=>x.id===id);if(!s)return;selected=id;$('story-select').value=id;loadEditor(s);tab('studio');}
function currentDraft(){return {...baseDraft,style:$('story-style').value,language:$('story-language').value,target_seconds:Number($('duration').value),titles:$('alt-titles').value.split('\n').map(x=>x.trim()).filter(Boolean),pinned_comment:$('pinned-comment').value,sources:$('draft-sources').value.split('\n').map(x=>x.trim()).filter(Boolean),voice:$('voice').value,speed:Number($('voice-speed').value),title:$('edit-title').value,status:$('edit-status').value,description:$('description').value,tags:$('tags').value.split(',').map(x=>x.trim()).filter(Boolean),thumbnail:$('thumbnail').value,scenes:[...document.querySelectorAll('.scene')].map(s=>Object.fromEntries([...s.querySelectorAll('[data-field]')].map(i=>[i.dataset.field,i.value])))};}
async function job(path,body){await api(path,'POST',body);notice('Job queued. Track progress under Agent activity.');await refresh();}
function storyPath(t){if(!selected)throw Error('Choose a story first');return '/stories/'+selected+'/'+t;}
$('connect').onclick=()=>action(async()=>{token=$('token').value.trim();await api('/state');sessionStorage.setItem('storyhunter-token',token);$('token').value='';notice('Workspace connected.');await refresh();tab('overview');});
$('refresh').onclick=()=>refresh();$('search').oninput=lists;$('filter').onchange=lists;$('sort').onchange=lists;$('story-select').onchange=e=>selectStory(e.target.value);
$('scan-hn').onclick=()=>action(()=>job('/discover',{source:'hn',limit:Number($('limit').value)}));
$('scan-chan').onclick=()=>action(()=>job('/discover',{source:'chan',limit:Number($('limit').value),board:$('board').value,confirmed:$('chan-terms').checked}));
$('import').onclick=()=>action(async()=>{const parsed=JSON.parse($('import-json').value);const r=await api('/import','POST',{leads:Array.isArray(parsed)?parsed:parsed.leads,authorized:$('import-terms').checked});notice(r.added+' new leads imported.');await refresh();});
$('research').onclick=()=>action(()=>job(storyPath('research'),{}));$('draft').onclick=()=>action(()=>{if(dirty&&!confirm('Replace unsaved changes with an AI draft?'))return;dirty=false;return job(storyPath('draft'),storyOptions());});
$('add-scene').onclick=()=>{if($('scenes').children.length<24){addScene();markDirty();}};
for(const id of ['edit-title','edit-status','description','tags','thumbnail','alt-titles','pinned-comment','draft-sources','story-style','duration'])$(id).oninput=markDirty;
$('story-language').oninput=()=>{if(!narratorExplicit)syncVoices(defaultVoiceFor($('story-language').value));markDirty();};
$('save').onclick=()=>action(async()=>{await api(storyPath('draft'),'PUT',{draft:currentDraft(),revision:loadedRevision});dirty=false;loadedRevision=null;notice('Draft saved. Approval reset.');await refresh();});
$('approve').onclick=()=>action(async()=>{if(dirty)throw Error('Save changes first');await api(storyPath('approve'),'POST',{confirmed:$('approved').checked,revision:loadedRevision});notice('Draft approved.');await refresh();});
$('render').onclick=()=>action(()=>job(storyPath('render'),{}));
function saveBlob(blob,name){const u=URL.createObjectURL(blob);const a=el('a');a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);}
$('download').onclick=()=>action(async()=>{const r=await fetch('/api'+storyPath('video'),{headers:{Authorization:'Bearer '+token}});if(!r.ok)throw Error('Video not available');saveBlob(await r.blob(),'storyhunter-'+selected+'.mp4');});
$('export').onclick=()=>saveBlob(new Blob([JSON.stringify({draft:currentDraft(),research:$('dossier').textContent,approved:false},null,2)],{type:'application/json'}),'story-draft.json');
function storyOptions(){return {seconds:Number($('duration').value),style:$('story-style').value,language:$('story-language').value};}
function showReview(s){
  const c=s.checks;
  $('local-checks').textContent=c?c.words+' words • ~'+c.estimated_seconds+' sec. '+(c.warnings.join(' ')||'No mechanical warnings.'):'Save a draft for checks.';
  const r=s.review;
  $('critic-output').textContent=r?Object.entries(r.scores||{}).map(([k,v])=>k+': '+v+'/10').join('\n')+'\n\nStrengths:\n'+(r.strengths||[]).join('\n')+'\n\nSuggested changes:\n'+(r.changes||[]).join('\n')+'\n\nRisk flags:\n'+(r.risk_flags||[]).join('\n'):'No independent critique yet.';
}
$('batch-run').onclick=()=>action(()=>job('/pipeline',{count:Number($('batch-count').value),seconds:Number($('batch-duration').value),style:$('batch-style').value,language:$('batch-language').value,scan:$('batch-scan').checked,confirmed:$('batch-confirm').checked}));
$('story-pipeline').onclick=()=>action(async()=>{if(!confirm('Run research, writing and critique? AI calls may incur charges. This replaces the current draft.'))return;if(dirty&&!confirm('Discard unsaved edits?'))return;dirty=false;await job(storyPath('pipeline'),{...storyOptions(),confirmed:true,critique:true});});
$('critique').onclick=()=>action(()=>job(storyPath('critique'),{}));
$('save-notes').onclick=()=>action(async()=>{if(dirty&&!confirm('Save notes and discard unsaved script edits?'))return;await api(storyPath('research'),'PUT',{research:$('manual-notes').value,revision:loadedRevision});dirty=false;loadedRevision=null;notice('Research notes saved. Approval reset.');await refresh();});
$('package').onclick=()=>action(async()=>{const r=await fetch('/api'+storyPath('package'),{headers:{Authorization:'Bearer '+token}});if(!r.ok)throw Error('Package not available');saveBlob(await r.blob(),'storyhunter-production.zip');});
let cinemaBlob='',cinemaLoaded='';
function clearCinemaPlayer(){
  const player=$('cinema-player');player.pause();player.removeAttribute('src');player.load();player.hidden=true;
  if(cinemaBlob)URL.revokeObjectURL(cinemaBlob);cinemaBlob='';cinemaLoaded='';
}
function showCinema(s){
  const cfg=state.settings.cinema||{},source=$('cinema-source').value;
  const preview=!dirty&&s?s.cinema:null,review=preview?.review;
  if(cinemaLoaded&&cinemaLoaded!==preview?.id)clearCinemaPlayer();
  $('cinema-config').textContent=!cfg.subtitle_filter?'Stock captions need FFmpeg with the subtitles (libass) filter. See README.':!cfg.installed?'Stock engine not installed. See README.':!cfg.sources?.[source]?'Set the selected stock provider API key.':$('cinema-vision').checked&&!cfg.vision?'Set the vision API key or uncheck AI review.':'Stock provider configured.';
  $('cinema-run').disabled=dirty||!s?.draft||!cfg.installed||!cfg.subtitle_filter||!cfg.sources?.[source]||($('cinema-vision').checked&&!cfg.vision);
  $('cinema-ai-review').hidden=!preview||!cfg.vision||!!review?.mechanical_issues?.length||review?.vision_status==='complete';
  $('cinema-ai-review').disabled=review?.vision_status==='pending';
  $('cinema-ai-review').textContent=review?.vision_status==='failed'?'Retry AI review':'Review saved video with AI';
  $('cinema-watch').hidden=!preview;
  $('cinema-suggestions').hidden=!review?.suggested_terms?.length;
  $('cinema-deliver').disabled=!preview||!s?.approved||state.settings.role!=='editor'||!!review?.mechanical_issues?.length||review?.vision_status==='pending';
  $('cinema-report').textContent=review?'Decision: '+review.decision.toUpperCase()+' ('+review.mode+')\nDuration: '+(review.duration??'unavailable')+'s\n'+(review.vision_error?review.vision_error+'\n':review.vision_status==='pending'?'AI review in progress.\n':'')+(review.mechanical_issues||[]).join('\n')+'\n'+(review.findings||[]).join('\n')+'\n'+(review.suggested_terms||[]).map(x=>'Scene '+x.scene+': '+x.search_term).join('\n')+'\n'+review.note:'No current visual review.';
}
function selectedPreview(){
  const s=state.stories.find(x=>x.id===selected);
  if(dirty||!s?.cinema)throw Error('Render current saved draft first');
  return s.cinema;
}
$('cinema-source').onchange=$('cinema-vision').onchange=()=>showCinema(state.stories.find(x=>x.id===selected));
$('cinema-run').onclick=()=>action(()=>job(storyPath('cinema'),{source:$('cinema-source').value,vision:$('cinema-vision').checked,confirmed:$('cinema-confirm').checked,revision:loadedRevision}));
$('cinema-watch').onclick=()=>action(async()=>{
  const p=selectedPreview(),sid=selected;
  notice('Loading actual rendered preview…');
  const r=await fetch('/api/stories/'+sid+'/cinema/'+p.id+'/video',{headers:{Authorization:'Bearer '+token}});
  if(!r.ok)throw Error('Preview unavailable');
  const b=await r.blob();if(selected!==sid||selectedPreview().id!==p.id)return;
  clearCinemaPlayer();cinemaBlob=URL.createObjectURL(b);cinemaLoaded=p.id;
  $('cinema-player').src=cinemaBlob;$('cinema-player').hidden=false;notice('Actual video loaded.');
});
$('cinema-ai-review').onclick=()=>action(async()=>{
  const p=selectedPreview();if(!confirm('Send sampled frames of this saved video for AI review? API charges may apply. No new render is made.'))return;
  await job(storyPath('cinema/'+p.id+'/ai-review'),{confirmed:true,revision:loadedRevision});
});
$('cinema-suggestions').onclick=()=>action(async()=>{
  const p=selectedPreview();if(!confirm('Apply visual-only terms and invalidate old preview?'))return;
  await api(storyPath('cinema/'+p.id+'/apply-suggestions'),'POST',{confirmed:true,revision:loadedRevision});
  loadedRevision=null;await refresh();notice('Visual terms updated. Render again.');
});
$('cinema-deliver').onclick=()=>action(async()=>{
  const p=selectedPreview();if(!confirm('Deliver exact reviewed MP4? Verify visuals, audio, rights and facts first.'))return;
  await api(storyPath('cinema/'+p.id+'/deliver'),'POST',{confirmed:true,revision:loadedRevision,override:$('cinema-override').checked});
  await refresh();notice('Reviewed video delivered to workspace. Nothing published.');
});
function defaultVoiceFor(language){return state.settings.default_voices?.[language]||state.settings.default_voice;}
function syncVoices(preferred){
  const select=$('voice'), current=preferred||select.value||defaultVoiceFor($('story-language').value), catalog=state.settings.voices||[];
  if(!catalog.length)return;
  const signature=JSON.stringify(catalog.map(v=>[v.id,v.installed]));
  if(select.dataset.signature!==signature){
    select.replaceChildren();
    for(const engine of ['kokoro','espeak']){
      const group=el('optgroup');group.label=engine==='kokoro'?'Kokoro • neural voices':'eSpeak • basic voices';
      for(const v of catalog.filter(v=>v.engine===engine)){
        const opt=el('option',v.name+' — '+v.language+(v.installed?'':' (install required)'));
        opt.value=v.id;opt.disabled=!v.installed;group.append(opt);
      }select.append(group);
    }select.dataset.signature=signature;
  }
  if([...select.options].some(o=>o.value===current))select.value=current;
}
$('voice').onchange=()=>{narratorExplicit=true;markDirty();};
$('voice-speed').oninput=()=>{$('voice-speed-label').textContent=Number($('voice-speed').value).toFixed(2)+'×';markDirty();};
let previewUrl='';
$('voice-preview').onclick=()=>action(async()=>{
  const b=$('voice-preview');b.disabled=true;notice('Generating local voice preview…');
  try{
    const r=await fetch('/api/voices/preview',{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:JSON.stringify({voice:$('voice').value,speed:Number($('voice-speed').value),text:$('voice-text').value})});
    if(!r.ok){let message='Preview failed ('+r.status+')';try{message=(await r.json()).error||message;}catch{}throw Error(message);}
    if(previewUrl)URL.revokeObjectURL(previewUrl);
    previewUrl=URL.createObjectURL(await r.blob());$('voice-audio').src=previewUrl;$('voice-audio').hidden=false;notice('Voice preview ready. Press play to audition.');
  }finally{b.disabled=false;}
});
if(token)refresh();else{tab('settings');notice('Enter the local access token printed by the server.');}setInterval(refresh,4000);
