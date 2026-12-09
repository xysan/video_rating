export function needsLegacyDashboard(css = globalThis.CSS) {
  return !css?.supports || ![
    ['container-type', 'size'], ['width', '1cqw'], ['height', '1cqh'],
    ['aspect-ratio', '1.05'],
  ].every(([property, value]) => css.supports(property, value));
}

// Explicit geometry also works without container units or aspect-ratio.
export function legacyRailLayout(width, height, gap = 8) {
  const cardHeight = Math.max(0, Math.min(height * 0.88, width / 1.05));
  const cardWidth = cardHeight * 1.05;
  const columns = Math.max(1, Math.floor((width + gap) / (Math.max(260, cardWidth) + gap)));
  return { columns, cardWidth, cardHeight, slotWidth: Math.max(0, (width - gap * (columns - 1)) / columns) };
}

export function installLegacyDashboard(root, onRailLayout) {
  let frame = 0;
  let stopped = false;
  const set = (node, key, value) => {
    const next = `${value}px`;
    if (node.style.getPropertyValue(key) !== next) node.style.setProperty(key, next);
  };
  function sizeCard(card, width, height) {
    if (!card) return;
    set(card, '--legacy-width', width);
    set(card, '--legacy-height', height);
    set(card, '--dashboard-card-text', width * 0.04);
    set(card, '--dashboard-publish-text', width * 0.038);
    set(card, '--dashboard-medal-size', width * 0.22);
    set(card, '--legacy-medal-top', -width * 0.0425 - 2);
    set(card, '--legacy-medal-left', -width * 0.04);
    set(card, '--legacy-cover-height', Math.max(0, width - 2) * 9 / 16);
    // Compatibility mode uses flow spacing instead of fixed pixel nudges.
  }
  function measure() {
    frame = 0;
    if (stopped) return;
    root.querySelectorAll('.rank-slot').forEach(slot => {
      const width = Math.min(slot.clientWidth, slot.clientHeight * 1.04);
      sizeCard(slot.querySelector('.rank-card'), width, width / 1.08);
    });
    const rail = root.querySelector('.video-rail[role="region"]');
    if (rail && rail.clientWidth && rail.clientHeight) {
      const layout = legacyRailLayout(rail.clientWidth, rail.clientHeight);
      onRailLayout(layout.columns, layout.slotWidth, layout.slotWidth + 8);
      rail.querySelectorAll('.video-card').forEach(card => sizeCard(card, layout.cardWidth, layout.cardHeight));
    }
  }
  function schedule() {
    if (!frame && !stopped) frame = requestAnimationFrame(measure);
  }
  const observer = typeof ResizeObserver === 'function' ? new ResizeObserver(schedule) : null;
  observer?.observe(root);
  root.querySelectorAll('.dashboard-card-panel').forEach(panel => observer?.observe(panel));
  const mutations = new MutationObserver(schedule);
  mutations.observe(root, { childList: true, subtree: true });
  window.addEventListener('resize', schedule);
  document.addEventListener('fullscreenchange', schedule);
  root.addEventListener('load', schedule, true);
  // Older WebViews have no ResizeObserver; measure on a modest interval as well.
  const timer = observer ? null : setInterval(schedule, 500);
  schedule();
  return () => {
    stopped = true;
    cancelAnimationFrame(frame);
    observer?.disconnect();
    mutations.disconnect();
    clearInterval(timer);
    window.removeEventListener('resize', schedule);
    document.removeEventListener('fullscreenchange', schedule);
    root.removeEventListener('load', schedule, true);
  };
}
