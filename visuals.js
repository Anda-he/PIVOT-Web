/* Web-native figures backed by the archived measured scores and paper tables. */
const C={ink:'#0a2b35',muted:'#53696d',red:'#c8372d',teal:'#314f50',blue:'#607f99',gray:'#8b9fa2',grid:'#dce5e6',light:'#eaf3f9',green:'#28735d'};
const $=s=>document.querySelector(s);
const $$=s=>[...document.querySelectorAll(s)];
const f3=n=>Number(n).toFixed(3);
const f1=n=>Number(n).toFixed(1);
const signed=n=>(n>=0?'+':'−')+f3(Math.abs(n));
function draw(el,w,h,content,title){
  el.innerHTML='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+w+' '+h+'" width="100%" height="'+h+'" role="img"><title>'+title+'</title>'+content+'</svg>';
}
const txt=(x,y,t,opts='')=>'<text x="'+x+'" y="'+y+'" '+opts.replace(/fill="([^"]+)"/g,'style="fill:$1"')+'>'+t+'</text>';
const line=(x1,y1,x2,y2,color=C.grid,ext='')=>'<line x1="'+x1+'" y1="'+y1+'" x2="'+x2+'" y2="'+y2+'" stroke="'+color+'" '+ext+'/>';
const circle=(x,y,r,fill,extra='')=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+fill+'" '+extra+'/>';
const rect=(x,y,w,h,fill,extra='')=>'<rect x="'+x+'" y="'+y+'" width="'+Math.max(0,w)+'" height="'+Math.max(0,h)+'" fill="'+fill+'" '+extra+'/>';
const svgWidth=el=>Math.max(285,Math.floor(el.clientWidth||500));
function active(button,selector){
  $$(selector).forEach(b=>{const on=b===button;b.classList.toggle('active',on);b.setAttribute('aria-pressed',String(on));});
}
function sprite(el,meta,index){
  const col=index%meta.cols,row=Math.floor(index/meta.cols);
  el.style.aspectRatio=(meta.width||224)+' / '+(meta.height||224);
  el.style.backgroundImage='url("assets/'+meta.file+'")';
  el.style.backgroundSize=(meta.cols*100)+'% '+(meta.rows*100)+'%';
  el.style.backgroundPosition=(meta.cols>1?100*col/(meta.cols-1):0)+'% '+(meta.rows>1?100*row/(meta.rows-1):0)+'%';
}
let teaserControls=[50,65,70],teaserIndex=2,teaserTimer=null,teaserPlaying=false;
function drawTeaser(){
  if(!traceData)return;
  const el=$('#teaser-chart'),w=svgWidth(el),compact=w<500,h=compact?183:215,m={l:35,r:17,t:30,b:36};
  const pw=w-m.l-m.r,ph=h-m.t-m.b,x=t=>m.l+(t-50)/40*pw,y=v=>m.t+(1-v/.4)*ph;
  const d=traceData.cases.failure,control=teaserControls[teaserIndex];
  let s='';
  s+=rect(x(67),m.t,x(90)-x(67),ph,'#f2e8e5');
  [0,.2,.4].forEach(v=>{s+=line(m.l,y(v),w-m.r,y(v),'#cbd9da');s+=txt(m.l-6,y(v)+4,v.toFixed(1),'text-anchor="end" class="axis-label"')});
  [50,60,70,80,90].forEach(v=>s+=txt(x(v),h-19,v,'text-anchor="middle" class="axis-label"'));
  s+=txt(m.l,12,'Display score','class="axis-label"');s+=txt(w-m.r,h-1,'Control step','text-anchor="end" class="axis-label" font-size="9"');
  s+=line(x(67),m.t-5,x(67),h-m.b,C.red,'stroke-width="1.4" stroke-dasharray="4 4"');
  s+=txt(x(67),m.t-10,'Grasp lost · 67','text-anchor="middle" font-weight="700" font-size="'+(compact?10:12)+'" fill="'+C.red+'"');
  for(const [key,color] of [['topreward',C.gray],['pivot',C.red]]){
    const points=d.scores[key].filter(p=>p[0]>=50&&p[0]<=90);
    s+='<polyline points="'+points.map(p=>x(p[0]).toFixed(2)+','+y(p[1]).toFixed(2)).join(' ')+'" fill="none" stroke="'+color+'" stroke-width="'+(key==='pivot'?3:2.2)+'" stroke-linecap="round" stroke-linejoin="round"/>';
    points.forEach(p=>s+=circle(x(p[0]),y(p[1]),2.5,color));
    const point=points.find(p=>p[0]===control);
    if(point)s+=circle(x(control),y(point[1]),5.8,color,'stroke="white" stroke-width="2"');
  }
  s+=line(x(control),m.t,x(control),h-m.b,C.ink,'opacity=".5" stroke-width="1.2"');
  draw(el,w,h,s,'Measured PIVOT and TOPReward scores around contact loss at control 67 (shaded period follows loss); separate fixed display scales.');
  $$('.teaser-frame').forEach(frame=>frame.classList.toggle('selected',Number(frame.dataset.control)===control));
}
function pauseTeaser(){
  clearTimeout(teaserTimer);teaserTimer=null;teaserPlaying=false;
  const b=$('#teaser-play');b.setAttribute('aria-pressed','false');b.querySelector('.play-icon').textContent='▶';b.querySelector('.play-text').textContent='Replay sequence';
}
function playTeaser(){
  if(!traceData)return;
  pauseTeaser();pauseTrace();pauseMatch();teaserPlaying=true;teaserIndex=0;
  const b=$('#teaser-play');b.setAttribute('aria-pressed','true');b.querySelector('.play-icon').textContent='Ⅱ';b.querySelector('.play-text').textContent='Pause';
  drawTeaser();
  function next(){
    if(!teaserPlaying)return;
    if(teaserIndex===teaserControls.length-1){pauseTeaser();return;}
    teaserIndex++;drawTeaser();
    teaserTimer=setTimeout(next,teaserIndex===1||teaserIndex===2?1250:650);
  }
  teaserTimer=setTimeout(next,650);
}
function initTeaser(){
  drawTeaser();
  const b=$('#teaser-play');b.disabled=false;b.addEventListener('click',()=>teaserPlaying?pauseTeaser():playTeaser());
  if('IntersectionObserver' in window){
    let hasPlayed=false;
    const observer=new IntersectionObserver(entries=>entries.forEach(e=>{
      if(!e.isIntersecting){if(teaserPlaying)pauseTeaser();return;}
      if(!hasPlayed && !matchMedia('(prefers-reduced-motion: reduce)').matches){
        hasPlayed=true;playTeaser();
      }
    }),{threshold:.58});
    observer.observe($('#hero-teaser'));
  }
}
let traceData, caseName='failure', camera='image', traceIndex=14;
let traceTimer=null,tracePlaying=false,traceStopIndex=null,traceSpeed=1;
function playbackState(id,playing){
  const b=$('#'+id);
  b.setAttribute('aria-pressed',String(playing));
  b.querySelector('.play-icon').textContent=playing?'Ⅱ':'▶';
  b.querySelector('.play-text').textContent=playing?'Pause':'Play';
}
function pauseTrace(){
  clearTimeout(traceTimer);traceTimer=null;tracePlaying=false;playbackState('trace-play',false);
  $('#overview .play-rate').textContent='1×';
}
function scheduleTrace(){
  const controls=traceData.cases[caseName].imageControls;
  const last=traceStopIndex===null?controls.length-1:traceStopIndex;
  if(!tracePlaying || traceIndex>=last){pauseTrace();return;}
  traceTimer=setTimeout(()=>{
    if(!tracePlaying)return;
    traceIndex++;updateTrace();scheduleTrace();
  },(controls[traceIndex+1]-controls[traceIndex])/traceData.fps*1000/traceSpeed);
}
function playTrace(stopIndex=null,speed=1){
  if(!traceData)return;
  pauseTeaser();pauseMatch();pauseTrace();traceStopIndex=stopIndex;traceSpeed=speed;
  const last=traceData.cases[caseName].imageControls.length-1;
  if(traceIndex>=last)traceIndex=0;
  tracePlaying=true;playbackState('trace-play',true);
  $('#overview .play-rate').textContent=speed+'×';
  updateTrace();scheduleTrace();
}
function replayLoss(){
  if(!traceData)return;
  pauseTrace();caseName='failure';camera='image';
  active($('[data-rollout="failure"]'),'[data-rollout]');
  active($('[data-camera="image"]'),'[data-camera]');
  const controls=traceData.cases.failure.imageControls;
  traceIndex=controls.findIndex(v=>v>=55);
  buildEventButtons();updateTrace();
  // Reveal the actual recorded loss window, not an interpolated animation.
  playTrace(controls.findIndex(v=>v>=100),0.5);
}
function traceChart(){
  if(!traceData)return;
  const d=traceData.cases[caseName],control=d.imageControls[traceIndex],el=$('#trace-chart'),w=svgWidth(el),h=w<400?270:300,m={l:40,r:16,t:46,b:38},pw=w-m.l-m.r,ph=h-m.t-m.b;
  const x=v=>m.l+v/d.terminal*pw,y=v=>m.t+(1-v)*ph;
  let s='';
  [0,.25,.5,.75,1].forEach(v=>{s+=line(m.l,y(v),w-m.r,y(v));s+=txt(m.l-6,y(v)+4,v.toFixed(v===0||v===1?0:2),'text-anchor="end" class="axis-label"');});
  [0,.25,.5,.75,1].forEach(t=>{const v=Math.round(t*d.terminal);s+=txt(x(v),h-20,v,'text-anchor="middle" class="axis-label"');});
  s+=txt((m.l+w-m.r)/2,h-4,'Control step','text-anchor="middle" class="axis-label"');
  s+=txt(m.l,13,'Display score','class="axis-label"');
  // A thin state ribbon is independent of the score curves.
  d.changes.forEach((p,i)=>{const end=i+1<d.changes.length?d.changes[i+1][0]:d.terminal; if(p[1]) s+=rect(x(p[0]),m.t-12,x(end)-x(p[0]),6,'#9ccfba');else s+=rect(x(p[0]),m.t-12,x(end)-x(p[0]),6,'#dce5e6');});
  d.keyEvents.filter(e=>e.control<d.terminal).forEach(e=>{s+=line(x(e.control),m.t,x(e.control),h-m.b,'#a7b6b8','stroke-dasharray="3 4"');s+='<path d="M'+(x(e.control)-4)+' '+(m.t-22)+' L'+(x(e.control)+4)+' '+(m.t-22)+' L'+x(e.control)+' '+(m.t-16)+'Z" fill="'+C.teal+'"/>';});
  for (const [key,color] of [['topreward',C.gray],['pivot',C.red]]){
    const points=d.scores[key];
    s+='<polyline points="'+points.map(p=>x(p[0]).toFixed(2)+','+y(p[1]).toFixed(2)).join(' ')+'" fill="none" stroke="'+color+'" stroke-width="'+(key==='pivot'?2.8:2)+'" stroke-linecap="round" stroke-linejoin="round"/>';
    // Dots are actual model evaluations, not synthetic samples.
    points.forEach(p=>{s+=circle(x(p[0]),y(p[1]),key==='pivot'?1.45:1.2,color);});
    const last=points.filter(p=>p[0]<=control).at(-1);
    if(last)s+=circle(x(last[0]),y(last[1]),5,color,'stroke="white" stroke-width="1.6"');
  }
  s+=line(x(control),m.t-16,x(control),h-m.b,C.ink,'stroke-width="1.4" stroke-dasharray="4 3"');
  draw(el,w,h,s,'The selected recorded trajectory: PIVOT and TOPReward display scores; cursor marks current observation and green state ribbon denotes recorded contact.');
}
function updateTrace(){
  if(!traceData)return;
  const d=traceData.cases[caseName];traceIndex=Math.min(traceIndex,d.imageControls.length-1);
  const control=d.imageControls[traceIndex],state=d.changes.filter(p=>p[0]<=control).at(-1)[1];
  sprite($('#scene-frame'),d.images[camera],traceIndex);
  $('#scene-frame').setAttribute('aria-label',(camera==='image'?'Front':'Wrist')+' camera, control '+control+', mug '+(state?'held':'not held'));
  $('#state-badge').className='state-label '+(state?'held':'lost');
  $('#state-badge').innerHTML='<i class="mini-dot '+(state?'green':'teal')+'"></i> '+(state?'Mug held':'Mug not held');
  $('#control-label').textContent='Control '+control+' / '+d.terminal;
  $('#time-label').textContent=(control/traceData.fps).toFixed(2)+' s';
  const event=d.keyEvents.find(e=>e.control<d.terminal);const next=d.imageControls.find(v=>v>=event.control);
  $('#trace-event').textContent=event.label+' at '+event.control+' · next stored frame '+next;
  $('#timeline-count').textContent=traceIndex+1+' / '+d.imageControls.length;
  const slider=$('#timeline-slider');slider.max=d.imageControls.length-1;slider.value=traceIndex;slider.setAttribute('aria-valuetext','Control '+control);
  for(const [method,id] of [['pivot','pivot'],['topreward','top']]){
    const last=d.scores[method].filter(v=>v[0]<=control).at(-1);
    $('#'+id+'-value').textContent=last?f3(last[1]):'—';
    $('#'+id+'-sample').textContent=last?'Measured at control '+last[0]:'Not yet scored';
  }
  traceChart();
}
function buildEventButtons(){
  const d=traceData.cases[caseName];$('#event-jumps').replaceChildren();
  const events=[{label:'Start',control:0},...d.keyEvents];
  for(const e of events){
    const b=document.createElement('button');b.className='event-chip';b.textContent=e.label+' · '+e.control;
    b.addEventListener('click',()=>{pauseTrace();traceIndex=d.imageControls.findIndex(v=>v>=e.control);if(traceIndex<0)traceIndex=d.imageControls.length-1;updateTrace()});
    $('#event-jumps').append(b);
  }
}
fetch('assets/timeline.json').then(r=>{if(!r.ok)throw Error('Trace unavailable');return r.json()}).then(d=>{
  traceData=d;
  initTeaser();
  $$('[data-rollout]').forEach(b=>b.addEventListener('click',()=>{pauseTrace();caseName=b.dataset.rollout;active(b,'[data-rollout]');const d=traceData.cases[caseName];traceIndex=d.imageControls.findIndex(v=>v>=d.keyEvents[0].control);buildEventButtons();updateTrace()}));
  $$('[data-camera]').forEach(b=>b.addEventListener('click',()=>{camera=b.dataset.camera;active(b,'[data-camera]');updateTrace()}));
  $('#timeline-slider').addEventListener('input',e=>{pauseTrace();traceIndex=Number(e.target.value);updateTrace()});
  $('#trace-play').disabled=false;
  $('#trace-play').addEventListener('click',()=>tracePlaying?pauseTrace():playTrace());
  $('#replay-moment').addEventListener('click',()=>{
    // Scroll first, then play when the viewer can actually see the frames.
    pauseTrace();caseName='failure';camera='image';
    const panel=$('.explorer-panel');
    let attempts=0;
    function startWhenVisible(){
      const box=panel.getBoundingClientRect();
      if(box.top<innerHeight*.72 && box.top>-box.height*.7){replayLoss();return;}
      if(++attempts<30)setTimeout(startWhenVisible,100);
    }
    setTimeout(startWhenVisible,100);
  });
  buildEventButtons();updateTrace();
}).catch(()=>{$('#trace-chart').textContent='The interactive trace could not be loaded. The full videos remain available below.'});

const defaultMatchIndex=14;
let matchData,matchIndex=defaultMatchIndex,matchProfile='weights';
const matchVideo=$('#match-preview');
let previewActive=false, previewDone=false, previewTick=0;
function endMatchPreview(restore){
  if(!previewActive)return;
  previewActive=false;
  cancelAnimationFrame(previewTick);
  matchVideo.pause();
  $('#match-query').classList.remove('previewing');
  matchPlaying=false;
  playbackState('match-play',false);
  if(restore){
    const chart=$('#match-chart');
    chart.classList.add('settling');
    matchIndex=defaultMatchIndex;
    updateMatch();
    setTimeout(()=>chart.classList.remove('settling'),360);
  }
}
function installMatchPreview(){
  const section=$('#method'),slider=$('#match-slider');
  let watch;
  function takeControl(){
    $('#match-chart').classList.remove('settling');
    previewDone=true;
    watch?.disconnect();
    endMatchPreview(false);
  }
  slider.addEventListener('pointerdown',takeControl);
  slider.addEventListener('keydown',takeControl);
  slider.addEventListener('input',takeControl,{capture:true});
  if(!('IntersectionObserver' in window)||matchMedia('(prefers-reduced-motion: reduce)').matches)return;
  function tick(){
    if(!previewActive)return;
    const frame=Math.floor(matchVideo.currentTime*15+.001);
    const i=Math.max(0,matchData.queryFrames.findLastIndex(f=>f<=frame));
    if(i!==matchIndex){matchIndex=i;updateMatch();}
    previewTick=requestAnimationFrame(tick);
  }
  watch=new IntersectionObserver(entries=>{
    if(!entries.some(entry=>entry.isIntersecting)||previewDone||document.hidden)return;
    watch.disconnect();
    previewDone=true;
    previewActive=true;
    matchPlaying=true;
    matchIndex=0;
    updateMatch();
    playbackState('match-play',true);
    matchVideo.currentTime=0;
    matchVideo.play().then(()=>{
      if(!previewActive)return;
      $('#match-query').classList.add('previewing');
      tick();
    }).catch(()=>endMatchPreview(true));
  },{threshold:.12});
  watch.observe(section.querySelector('#match-chart'));
  matchVideo.addEventListener('ended',()=>endMatchPreview(true));
  matchVideo.addEventListener('pause',()=>{if(previewActive)endMatchPreview(true);});
}

let matchTimer=null,matchPlaying=false;
function pauseMatch(){endMatchPreview(true);clearTimeout(matchTimer);matchTimer=null;matchPlaying=false;playbackState('match-play',false)}
function playMatch(){
  if(!matchData)return;
  pauseTeaser();pauseTrace();pauseMatch();
  if(matchIndex>=matchData.queryFrames.length-1)matchIndex=0;
  matchPlaying=true;playbackState('match-play',true);updateMatch();
  function next(){
    if(!matchPlaying)return;
    if(matchIndex>=matchData.queryFrames.length-1){pauseMatch();return;}
    matchIndex++;updateMatch();
    matchTimer=setTimeout(next,720);
  }
  matchTimer=setTimeout(next,720);
}
function matchingChart(){
  if(!matchData)return;
  const d=matchData,el=$('#match-chart'),w=svgWidth(el),h=222,m={l:39,r:15,t:30,b:35},pw=w-m.l-m.r,ph=h-m.t-m.b;
  const raw=d.rawMatches[matchIndex];const sum=raw.reduce((a,b)=>a+b,0);const values=matchProfile==='weights'?raw.map(v=>v/sum):raw;
  const max=matchProfile==='weights'?1:Math.ceil(d.maxMatch*20)/20,x=p=>m.l+p*pw,y=v=>m.t+(1-v/max)*ph;
  const layoutKey=[w,max].join('/');
  const ww=Math.max(2,pw/31);
  if(el.dataset.layout!==layoutKey){
    let axes='';
    [0,max/2,max].forEach(v=>{axes+=line(m.l,y(v),w-m.r,y(v))+txt(m.l-5,y(v)+4,v.toFixed(3).replace(/0+$/,'').replace(/\.$/,''),'text-anchor="end" class="axis-label"');});
    [0,.25,.5,.75,1].forEach(v=>{axes+=txt(x(v),h-18,v.toFixed(v===0||v===1?0:2),'class="axis-label" text-anchor="middle"');});
    axes+=txt((m.l+w-m.r)/2,h-3,'Reference phase','class="axis-label" text-anchor="middle"');
    for(const phase of d.phases)axes+=rect(x(phase)-ww/2,m.t,ww,ph,C.teal,'class="match-weight" rx="2"');
    axes+='<g class="phase-guide">'+line(0,m.t-6,0,h-m.b,C.red,'stroke-width="2" stroke-dasharray="5 3"')+txt(0,m.t-10,'','class="axis-label" fill="'+C.red+'" text-anchor="middle" font-weight="700"')+'</g>';
    draw(el,w,h,axes,'Normalized match weights across all 24 reference anchors and estimated phase.');
    el.dataset.layout=layoutKey;
  }
  el.classList.toggle('sweeping',previewActive||matchPlaying);
  el.querySelectorAll('.match-weight').forEach((bar,i)=>{
    bar.style.transform='scaleY('+values[i]/max+')';
    bar.style.fill=i===d.bestMatch[matchIndex]?C.teal:'#9eb8bb';
  });
  const phase=d.phase[matchIndex],guide=el.querySelector('.phase-guide');
  guide.style.transform='translateX('+x(phase)+'px)';
  guide.querySelector('text').textContent='P = '+f3(phase);
  $('#profile-legend-text').textContent=matchProfile==='weights'?'Share of match weight (sums to 1)':'Raw Gaussian matches (fixed scale)';
}
function updateMatch(){
  if(!matchData)return;const d=matchData,best=d.bestMatch[matchIndex];
  sprite($('#match-query'),d.query,matchIndex);sprite($('#match-reference'),d.reference,best);
  $('#match-query-caption').textContent='Query frame '+d.queryFrames[matchIndex];
  $('#match-reference-caption').textContent='Reference anchor '+(best+1)+' / 24';
  $('#match-query').setAttribute('aria-label','Query frame '+d.queryFrames[matchIndex]);
  $('#match-reference').setAttribute('aria-label','Strongest reference anchor '+(best+1));
  $('#phase-number').textContent=f3(d.phase[matchIndex]);
  $('#correction-number').textContent=signed(d.correction[matchIndex]);
  $('#progress-number').textContent=f3(d.progress[matchIndex]);
  $('#match-count').textContent=(matchIndex+1)+' / 24';$('#match-slider').value=matchIndex;
  $$('.reference-cell').forEach(e=>e.classList.toggle('matched',Number(e.dataset.anchor)===best));
  $$('.anchor-track i').forEach((e,i)=>e.classList.toggle('matched',i===best));
  matchingChart();
}
fetch('assets/matching.json').then(r=>{if(!r.ok)throw Error();return r.json()}).then(d=>{
  matchData=d;
  d.phases.forEach(()=>$('#anchor-track').append(document.createElement('i')));
  [0,3,6,9,13,16,20,23].forEach(i=>{
    const el=document.createElement('div');el.className='reference-cell';el.dataset.anchor=i;
    el.innerHTML='<div class="sprite-frame" role="img" aria-label="Reference anchor '+(i+1)+'"></div><span>'+Math.round(d.phases[i]*100)+'%</span>';
    sprite(el.querySelector('.sprite-frame'),d.reference,i);$('#reference-rail').append(el);
  });
  $('#match-slider').addEventListener('input',e=>{pauseMatch();matchIndex=Number(e.target.value);updateMatch()});
  $('#match-play').disabled=false;
  $('#match-play').addEventListener('click',()=>{
    previewDone=true;
    if(previewActive){endMatchPreview(false);return;}
    if(matchPlaying)pauseMatch();else playMatch();
  });
  installMatchPreview();
  $$('[data-match-profile]').forEach(b=>b.addEventListener('click',()=>{matchProfile=b.dataset.matchProfile;active(b,'[data-match-profile]');matchingChart()}));updateMatch();
}).catch(()=>{$('#match-chart').textContent='Reference example could not be loaded.'});

let depthMetric='voc';
const depth={
 voc:{pi0:[.790,.863,.742],pi05:[.792,.892,.654],openvla:[.564,.849,.768],siglip:.747,dino:.749},
 kendall:{pi0:[.695,.767,.630],pi05:[.699,.808,.528],openvla:[.466,.748,.630],siglip:.637,dino:.649}
};
function drawDepth(){
  const el=$('#depth-chart'),w=svgWidth(el),h=300,m={l:44,r:23,t:32,b:43},pw=w-m.l-m.r,ph=h-m.t-m.b,x=i=>m.l+pw*(.12+.38*i),y=v=>m.t+(1-v)/.6*ph;
  const d=depth[depthMetric];let s='';
  [.4,.5,.6,.7,.8,.9,1].forEach(v=>{s+=line(m.l,y(v),w-m.r,y(v));s+=txt(m.l-7,y(v)+4,v.toFixed(1),'text-anchor="end" class="axis-label"');});
  ['Early','Middle','Late'].forEach((v,i)=>s+=txt(x(i),h-17,v,'class="axis-label" text-anchor="middle" font-weight="700"'));
  s+=rect(x(1)-pw*.12,m.t,pw*.24,ph,'#eaf3f9','opacity=".55"');
  for (const [key,style,offset] of [['siglip','3 3',-2],['dino','7 3',9]]){
    s+=line(m.l,y(d[key]),w-m.r,y(d[key]),'#93a4a8','stroke-dasharray="'+style+'" stroke-width="1.4"');
    // The legend identifies both baselines; values remain accessible in data details.
  }
  const models=[['pi05','π₀.₅',C.red,[6,13,18]],['pi0','π₀',C.teal,[6,13,18]],['openvla','OpenVLA',C.blue,[6,15,32]]];
  for(const [key,label,color,layers] of models){
    const vals=d[key];
    s+='<polyline class="result-trace" pathLength="1" points="'+vals.map((v,i)=>x(i)+','+y(v)).join(' ')+'" fill="none" stroke="'+color+'" stroke-width="2.4" stroke-linejoin="round"/>';
    vals.forEach((v,i)=>{s+='<g class="result-dot" style="--mark-delay:'+(i*110)+'ms"><title>'+label+' layer '+layers[i]+': '+f3(v)+'</title>'+circle(x(i),y(v),4.5,color,'stroke="white" stroke-width="1.2"')+'</g>';});
  }
  const legend=[['π₀.₅',C.red],['π₀',C.teal],['OpenVLA',C.blue]];
  legend.forEach(([label,col],i)=>{const xx=m.l+i*(pw/3);s+=line(xx,14,xx+15,14,col,'stroke-width="2.6"');s+=txt(xx+19,18,label,'class="axis-label" font-weight="700"')});
  s+=txt(m.l, h-3,'Best visual layers: SigLIP '+f3(d.siglip)+' · DINOv2 '+f3(d.dino),'class="axis-label"');
  draw(el,w,h,s,'Measured early, middle and late layer performance. π0 and π0.5 layers 6, 13, 18; OpenVLA layers 6, 15, 32. Dashed lines: best visual encoders.');
}
function globalChart(selector, metric){
  const el=$(selector),w=svgWidth(el),h=205,m={l:94,r:45,t:20,b:24},pw=w-m.l-m.r;
  const rows=metric==='voc'?[['PIVOT (π₀.₅)',.892],['Robometer',.840],['TOPReward',.798],['PROGRESSOR',.612]]:[['PIVOT (π₀.₅)',.808],['Robometer',.720],['TOPReward',.656],['PROGRESSOR',.485]],rh=39;let s='';
  rows.forEach(([name,v],i)=>{const yy=m.t+i*rh,col=i===0?C.red:C.gray;s+=txt(m.l-8,yy+4,name,'text-anchor="end" class="chart-label"'+(i===0?' font-weight="700"':''));
    s+=rect(m.l,yy-5,pw,10,'#e9eeee','rx="2"');s+=rect(m.l,yy-5,v*pw,10,col,'rx="2" class="result-bar" style="--mark-delay:'+(i*85)+'ms"');s+=txt(w-m.r+8,yy+4,f3(v),'class="chart-label result-number" font-weight="700" fill="'+col+'" data-row="'+i+'"');
  });
  [0,.5,1].forEach(v=>s+=txt(m.l+pw*v,h-10,v,'text-anchor="middle" class="axis-label"'));
  draw(el,w,h,s,'Temporal ordering '+(metric==='voc'?'VOC0':'Kendall tau b')+' values for PIVOT, Robometer, TOPReward and PROGRESSOR; bars start at zero.');
}
const localRows=[
 ['PIVOT (π₀.₅)',[99.4,84.4,85.0,69.1,87.4],true],
 ['PIVOT (SigLIP)',[66.1,72.8,81.6,59.1,69.1],false],
 ['PIVOT (DINOv2)',[65.8,77.5,64.4,62.2,67.1],false],
 ['Robometer',[73.8,57.5,69.1,54.1,65.6],false],
 ['TOPReward',[73.7,63.8,48.4,63.4,64.6],false],
 ['PIVOT (other-task ref.)',[72.1,43.6,56.1,28.7,54.5],false]
];
const tbody=$('#local-matrix tbody');
for(const [name,vals,ours] of localRows){
  const tr=document.createElement('tr');if(ours)tr.className='ours';if(name.includes('other-task'))tr.className='stress-row';
  const th=document.createElement('th');th.scope='row';th.textContent=name;tr.append(th);
  [vals[4], ...vals.slice(0,4)].forEach(v=>{const td=document.createElement('td');td.textContent=f1(v)+'%';td.style.setProperty('--cell-value',v+'%');
    td.style.backgroundColor=ours?'rgba(200,55,45,'+(.045+v*.0017)+')':'rgba(49,79,80,'+(.025+v*.0015)+')';tr.append(td)});
  tbody.append(tr);
}
const actionData={pro:[['PIVOT',64.8],['Random',49.3],['Base policy',49.0],['TOPReward',48.3],['Robometer',47.3]]};
function dotPlot(id,rows){
  const el=$(id),w=svgWidth(el),h=218,m={l:90,r:34,t:18,b:27},pw=w-m.l-m.r,x=v=>m.l+v/100*pw,rh=33;let s='';
  [0,25,50,75,100].forEach(v=>{s+=line(x(v),m.t-8,x(v),h-m.b);s+=txt(x(v),h-10,v+'%','text-anchor="middle" class="axis-label"');});
  rows.forEach(([name,v],i)=>{const yy=m.t+i*rh,col=i===0?C.red:C.gray;
    s+=txt(m.l-8,yy+4,name,'text-anchor="end" class="chart-label"'+(i===0?' font-weight="700"':''));
    const delay = i === 0 ? 1250 : (i - 1) * 65;
    s+='<g style="--label-delay:'+ (delay+640) +'ms">';
    s+=line(m.l,yy,x(v),yy,'#dce5e6','stroke-width="2" class="result-stem" style="--mark-delay:'+delay+'ms"');s+=circle(x(v),yy,i===0?6:4.8,col,'stroke="white" stroke-width="1" class="result-dot" style="--mark-delay:'+delay+'ms"');s+=txt(x(v)+9,yy+4,f1(v)+'%','class="chart-label result-number" font-weight="700" fill="'+col+'" data-row="'+i+'"')+'</g>';
  });
  draw(el,w,h,s,'Success rate by action selector; common zero to one hundred percent scale.');
}
function bcSeeds(){
  const el=$('#bc-seeds'), w=svgWidth(el), height=264;
  const left=41, right=w-12, bottom=218, top=26;
  const y=value=>bottom-value/60*(bottom-top);
  const rows=[['Uniform',24.6,3.7,C.blue],['TOPReward',23.9,1.9,C.gray],['PIVOT',43.1,7.6,C.red]];
  let chart='';
  for(const value of [0,15,30,45,60]){
    chart+=line(left,y(value),right,y(value));
    chart+=txt(left-5,y(value)+4,value+'%','class="axis-label" text-anchor="end"');
  }
  const slot=(right-left)/rows.length, width=Math.min(70,slot*.54);
  rows.forEach(([name,mean,sd,color],i)=>{
    const x=left+slot*(i+.5), delay=name==='PIVOT'?1250:i*105;
    chart+=rect(x-width/2,y(mean),width,bottom-y(mean),color,'rx="3" class="bc-column" style="--mark-delay:'+delay+'ms"');
    chart+='<g class="bc-tip" style="--mark-delay:'+delay+'ms">'+line(x,y(mean-sd),x,y(mean+sd),C.ink);
    for(const v of [mean-sd,mean+sd]) chart+=line(x-5,y(v),x+5,y(v),C.ink);
    chart+=txt(x,y(mean+sd)-9,f1(mean)+'%','text-anchor="middle" class="chart-label" font-weight="700" fill="'+color+'"')+'</g>';
    chart+=txt(x,bottom+23,name,'text-anchor="middle" class="chart-label"');
  });
  draw(el,w,height,chart,'Mean policy success across three training seeds with one sample standard deviation.');
}
function bcTasks(){
  const el=$('#bc-task-chart'),w=svgWidth(el),left=110,right=w-46,top=34,band=64;
  const rows=[['Soup + sauce',18.7,11.3,39.3],['Stove + moka pot',23.3,24.7,45.3],['Two mugs',34.7,34.0,31.3],['Book + caddy',30.0,33.3,82.7],['Mug + pudding',23.3,26.0,28.0],['Mug + microwave',17.3,14.0,32.0]];
  const colors=[C.blue,C.gray,C.red],bottom=top+band*rows.length;
  const x=v=>left+(right-left)*v/100;
  let chart='';
  ['Uniform','TOPReward','PIVOT'].forEach((label,i)=>{
    chart+=rect(9+i*87,4,9,9,colors[i],'rx="2"')+txt(23+i*87,13,label,'class="axis-label"');
  });
  for(const v of [0,25,50,75,100]){
    chart+=line(x(v),top,x(v),bottom)+txt(x(v),bottom+16,v+'%','class="axis-label" text-anchor="middle"');
  }
  rows.forEach(([task,...values],i)=>{
    const y=top+i*band+5;
    chart+=txt(left-8,y+22,task,'class="axis-label" text-anchor="end"');
    values.forEach((v,j)=>{
      const delay=j===2?1250+i*55:i*45+j*35;
      chart+='<g style="--label-delay:'+(delay+520)+'ms">';
      chart+=rect(left,y+j*14,x(v)-left,10,colors[j],'rx="2" class="result-bar" style="--mark-delay:'+delay+'ms"');
      chart+=txt(x(v)+5,y+j*14+9,f1(v),'class="axis-label result-number" fill="'+colors[j]+'"')+'</g>';
    });
  });
  draw(el,w,bottom+26,chart,'Policy success for six tasks, grouped by Uniform BC, TOPReward and PIVOT.');
}
function renderCharts(){drawDepth();globalChart('#global-chart','voc');globalChart('#kendall-chart','kendall');dotPlot('#action-pro',actionData.pro);bcSeeds();bcTasks();traceChart();matchingChart()}
renderCharts();
let resizeTimer;
window.addEventListener('resize',()=>{clearTimeout(resizeTimer);resizeTimer=setTimeout(renderCharts,100)});

document.addEventListener('visibilitychange',()=>{if(document.hidden){pauseTeaser();pauseTrace();pauseMatch()}});
$$('video:not(#match-preview)').forEach(v=>v.addEventListener('play',()=>{pauseTeaser();pauseTrace();pauseMatch()}));
if('IntersectionObserver' in window){
  const playbackObserver=new IntersectionObserver(entries=>entries.forEach(e=>{
    if(e.isIntersecting)return;
    if(e.target.id==='overview' && tracePlaying)pauseTrace();
    if(e.target.id==='method' && matchPlaying)pauseMatch();
  }),{threshold:0});
  playbackObserver.observe($('#overview'));playbackObserver.observe($('#method'));
}

let teaserResize;addEventListener('resize',()=>{clearTimeout(teaserResize);teaserResize=setTimeout(drawTeaser,100)});
