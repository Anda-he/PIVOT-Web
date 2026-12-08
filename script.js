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
// Do not play several large demonstration clips at once.
document.querySelectorAll('video').forEach(video => {
  video.addEventListener('play', () => {
    document.querySelectorAll('video').forEach(other => {
      if (other !== video) other.pause();
    });
  });
});
