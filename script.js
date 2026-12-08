const examples = {
  '00': ['Place both cans in the basket.', 'The incomplete rollout places the soup can but never places the tomato sauce.'],
  '02': ['Stove and moka pot.', 'Compare a complete execution with an incomplete training rollout.'],
  '04': ['Place the two mugs.', 'The two traces illustrate full and partial completion.'],
  '05': ['Place the book in the caddy.', 'The illustrated goal-reaching rollout subsequently loses the goal state.'],
  '06': ['Place the mug and pudding.', 'Compare the score traces through complete and incomplete task execution.'],
  '09': ['Place the mug in the microwave and close the door.', 'The incomplete rollout reaches insertion but never closes the door.']
};
const galleryImage = document.getElementById('gallery-image');
const galleryCaption = document.getElementById('gallery-caption');
document.querySelectorAll('.gallery-button').forEach(button => {
  button.addEventListener('click', () => {
    const id = button.dataset.case;
    const [title, description] = examples[id];
    galleryImage.src = 'assets/case-' + id + '.webp';
    galleryImage.alt = title + ' Progress traces for a goal-reaching and an incomplete trajectory.';
    galleryCaption.textContent = title + ' ' + description;
    document.querySelectorAll('.gallery-button').forEach(b => {
      const active = b === button;
      b.classList.toggle('active', active);
      b.setAttribute('aria-pressed', String(active));
    });
  });
});

// Play independent examples side by side on request; ordinary video playback
// still stops other videos. No automatic audio or background playback.
const videos=[...document.querySelectorAll('video')];
let paired=null;
function setPair(button,on){
  button.setAttribute('aria-pressed',String(on));
  button.querySelector('.play-icon').textContent=on?'Ⅱ':'▶';
  button.querySelector('.play-text').textContent=on?'Pause both':'Play both';
}
function stopPair(){
  if(!paired)return;
  const old=paired;paired=null;
  setPair(old.button,false);
  old.videos.forEach(v=>v.pause());
}
document.querySelectorAll('.pair-play').forEach(button=>{
  button.addEventListener('click',()=>{
    if(paired?.button===button){stopPair();return;}
    stopPair();videos.forEach(v=>v.pause());
    const pair=[...document.querySelectorAll('#'+button.dataset.pair+' video')];
    paired={button,videos:pair};
    setPair(button,true);
    pair.forEach(v=>{
      v.currentTime=0;
      v.play().catch(()=>{if(paired?.button===button)stopPair()});
    });
  });
});
videos.forEach(video=>{
  video.addEventListener('play',()=>{
    if(paired?.videos.includes(video))return;
    stopPair(); videos.forEach(other=>{if(other!==video)other.pause()});
  });
  video.addEventListener('ended',()=>{
    if(paired?.videos.includes(video) && paired.videos.every(v=>v.ended || v.paused))stopPair();
  });
  video.addEventListener('pause',()=>{
    if(paired?.videos.includes(video) && paired.videos.every(v=>v.paused))stopPair();
  });
});
document.addEventListener('visibilitychange',()=>{if(document.hidden){stopPair();videos.forEach(v=>v.pause())}});
if('IntersectionObserver' in window){
  const observer=new IntersectionObserver(entries=>entries.forEach(e=>{
    if(!e.isIntersecting && paired?.button.dataset.pair===e.target.id)stopPair();
  }),{threshold:0});
  document.querySelectorAll('.video-grid').forEach(el=>observer.observe(el));
}

// The front-page film is silent, visible-only autoplay. Respect a viewer's
// explicit pause as well as their system's reduced-motion setting.
(() => {
  const film=document.querySelector('#overview-film');
  if(!film || !('IntersectionObserver' in window)) return;
  const reduced=matchMedia('(prefers-reduced-motion: reduce)');
  let visible=false,automaticPause=false,manualPause=false;
  film.addEventListener('pause',()=>{
    if(automaticPause){automaticPause=false;return;}
    if(visible && !film.ended)manualPause=true;
  });
  film.addEventListener('play',()=>{manualPause=false;});
  const observer=new IntersectionObserver(([entry])=>{
    visible=entry.intersectionRatio>=0.3;
    if(visible && !manualPause && !reduced.matches && film.paused && !document.hidden){
      film.play().catch(()=>{});
    }else if(!visible && !film.paused){
      automaticPause=true;film.pause();
    }
  },{threshold:[0,.3]});
  observer.observe(film);
  reduced.addEventListener('change',e=>{if(e.matches && !film.paused){automaticPause=true;film.pause();}});
})();
