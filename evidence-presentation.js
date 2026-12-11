// The existing figure renderers size each SVG to its visible container.
(() => {
  const results = document.getElementById('results');
  const tablist = results.querySelector('.result-tabs');
  const tabs = Array.from(tablist.querySelectorAll('[role="tab"]'));
  const panels = tabs.map(tab => document.getElementById(tab.getAttribute('aria-controls')));
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  const redraw = {
    'global-chart': globalChart,
    'depth-chart': drawDepth,
    'mobile-local-chart': mobileLocal,
    'action-pro': () => dotPlot('#action-pro', actionData.pro),
    'action-libero': () => dotPlot('#action-libero', actionData.libero),
    'bc-seeds': bcSeeds,
    'bc-task-chart': bcTasks,
    'match-chart': matchingChart
  };
  let activeIndex = -1;

  function drawVisibleFigures(container) {
    for (const figure of container.querySelectorAll('.chart-canvas')) {
      if (figure.offsetWidth && !figure.closest('details:not([open])')) {
        redraw[figure.id]?.();
      }
    }
  }

  function select(index, animate) {
    if (index === activeIndex) return;
    activeIndex = index;
    tabs.forEach((tab, i) => {
      const selected = i === index;
      tab.setAttribute('aria-selected', String(selected));
      tab.tabIndex = selected ? 0 : -1;
      panels[i].hidden = !selected;
    });
    const panel = panels[index];
    drawVisibleFigures(panel);
    if (animate && !reduced.matches && panel.animate) {
      panel.animate([{opacity: .5, transform: 'translateY(5px)'}, {opacity: 1, transform: 'translateY(0)'}],
        {duration: 240, easing: 'ease-out'});
    }
  }

  function indexForHash(hash) {
    if (hash === '#results') return 0;
    return panels.findIndex(panel => '#' + panel.id === hash);
  }

  function activateTab(index) {
    select(index, true);
    history.replaceState(history.state, '', '#' + panels[index].id);
  }

  panels.forEach((panel, i) => {
    panel.setAttribute('role', 'tabpanel');
    panel.setAttribute('aria-labelledby', tabs[i].id);
    panel.tabIndex = 0;
  });
  tabs.forEach((tab, index) => {
    tab.addEventListener('click', () => activateTab(index));
    tab.addEventListener('keydown', event => {
      let next;
      switch (event.key) {
        case 'ArrowRight': next = (index + 1) % tabs.length; break;
        case 'ArrowLeft': next = (index + tabs.length - 1) % tabs.length; break;
        case 'Home': next = 0; break;
        case 'End': next = tabs.length - 1; break;
        default: return;
      }
      event.preventDefault();
      tabs[next].focus();
      activateTab(next);
    });
  });
  tablist.hidden = false;
  select(Math.max(0, indexForHash(location.hash)), false);

  // Reveal a deep-linked panel before the browser scrolls to its fragment.
  document.addEventListener('click', event => {
    const link = event.target.closest('a[href^="#"]');
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    const index = indexForHash(link.hash);
    if (index >= 0) select(index, true);
  }, true);
  window.addEventListener('hashchange', () => {
    const index = indexForHash(location.hash);
    if (index >= 0 && activeIndex !== index) {
      select(index, true);
      tablist.scrollIntoView({block: 'start', behavior: 'instant'});
    }
  });
  for (const detail of document.querySelectorAll('#method .evidence-detail, #results .evidence-detail')) {
    detail.addEventListener('toggle', () => {
      if (detail.open) drawVisibleFigures(detail);
    });
  }

  // Re-selecting a metric should leave its already-visible chart at rest.
  for (const section of [results, document.getElementById('method')]) {
    section.addEventListener('click', event => {
      const button = event.target.closest('button[data-metric],button[data-event],button[data-match-profile]');
      if (button?.getAttribute('aria-pressed') === 'true') event.stopPropagation();
    }, true);
  }
})();
