// Play independent examples side by side on request; ordinary video playback
// still stops other videos. No automatic audio or background playback.
const videos=[...document.querySelectorAll('video:not(.gain-film)')];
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

// The project film is revealed and played in its original inline container.
(() => {
  const film = document.querySelector('#overview-film');
  const stage = document.querySelector('#film-stage');
  const cover = document.querySelector('#film-cover');
  const play = document.querySelector('#film-cover-play');
  if (!film || !stage || !cover || !play) return;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const tiles = [...cover.querySelectorAll('[data-motion-src]')];
  let animated = false, pending = false;
  function stopCoverMotion() {
    cover.classList.remove('cover-animate');
    tiles.forEach(img => { if (img.dataset.stillSrc) img.src = img.dataset.stillSrc; });
  }
  function showCover() {
    cover.classList.remove('film-cover-exit');
    cover.removeAttribute('inert');
    cover.removeAttribute('aria-hidden');
    cover.hidden = false;
    stage.classList.add('cover-active');
    film.setAttribute('tabindex', '-1');
    film.setAttribute('aria-hidden', 'true');
  }
  function animateCover() {
    if (animated || reduced.matches || cover.hidden || document.hidden) return;
    animated = true;
    cover.classList.add('cover-animate');
    tiles.forEach(img => {
      img.dataset.stillSrc = img.getAttribute('src');
      img.src = img.dataset.motionSrc;
    });
    setTimeout(() => cover.classList.remove('cover-animate'), 3900);
  }
  showCover();
  function revealFilm() {
    if (!pending) return;
    pending = false;
    cover.classList.add('film-cover-exit');
    cover.setAttribute('inert','');
    cover.setAttribute('aria-hidden','true');
    setTimeout(() => { if (cover.classList.contains('film-cover-exit')) cover.hidden = true; }, reduced.matches ? 0 : 460);
    play.disabled = false;
    play.classList.remove('is-loading');
    play.querySelector('strong').textContent = 'Watch film';
    film.removeAttribute('tabindex');
    film.removeAttribute('aria-hidden');
    film.focus({preventScroll:true});
  }
  play.addEventListener('click', () => {
    if (pending) return;
    stopCoverMotion();
    pending = true;
    play.disabled = true;
    play.classList.add('is-loading');
    play.querySelector('strong').textContent = 'Loading film';
    // The first encoded frame matches the static cover. Keep the cover over the
    // video until an actual frame is ready, then crossfade in the same element.
    stage.classList.remove('cover-active');
    if (film.ended) film.currentTime = 0;
    film.play().then(() => {
      if ('requestVideoFrameCallback' in film) {
        film.requestVideoFrameCallback(revealFilm);
        setTimeout(revealFilm, 450);
      } else requestAnimationFrame(revealFilm);
    }).catch(revealFilm);
  });
  film.addEventListener('ended', () => {
    showCover();
    play.querySelector('strong').textContent = 'Replay film';
    play.setAttribute('aria-label', 'Replay the PIVOT project film, ' + Math.round(film.duration) + ' seconds');
    if (document.activeElement === film) play.focus({preventScroll:true});
  });
  if ('IntersectionObserver' in window) {
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.intersectionRatio >= .12) animateCover();
      if (!entry.isIntersecting) {
        stopCoverMotion();
        if (!film.paused) film.pause();
      }
    }, {threshold:[0,.12]});
    observer.observe(stage);
  } else animateCover();
  reduced.addEventListener('change', e => { if (e.matches) stopCoverMotion(); });
})();
