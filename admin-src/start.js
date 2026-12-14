root.addEventListener('click', async (ev) => {
  const el = ev.target.closest('[data-action]');
  if (!el || busy) return;
  const a = el.dataset.action,
    i = Number(el.dataset.index),
    id = el.dataset.id || '';
  if (
    view === 'editor' &&
    ['add-block', 'add-library', 'copy-block', 'clipboard-paste', 'insert-global'].includes(a) &&
    !canAddBlock()
  )
    return;
  const handler = adminActions.get(a);
  if (!handler) return;
  busy = true;
  try {
    if (editing?.pending) await editing.pending.catch(() => {});
    await handler({ a, el, i, id });
  } catch (e) {
    flash('', e.message);
  } finally {
    busy = false;
  }
});
window.addEventListener('beforeunload', (e) => {
  if (dirty) {
    e.preventDefault();
    e.returnValue = '';
  }
});
document.documentElement.classList.toggle("admin-dark",panelDark);
api('state')
  .then(async (d) => {
    await initRecovery();
    state = d;
    if (!isOwner()) view = ['pages', 'seo', 'requests', 'media', 'prices', 'menu', 'security'].find(canView);
    const id = new URLSearchParams(location.search).get('edit');
    const row = id && get(state.pages, id);
    if (row && can('drafts')) openEditor(row);
    else {
      render();
      if (id) flash('', 'Страница не найдена.');
    }
    refreshSecuritySummary();
    if (can('requests')) {
      requestBadge();
      setInterval(requestBadge, 60000);
    }
  })
  .catch((e) => {
    root.textContent = e.message;
  });
