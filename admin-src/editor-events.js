root.addEventListener('input', (ev) => {
  const el = ev.target;
  if (!el.matches('[data-field], [data-price]')) return;
  const scope = el.closest('[data-scope]')?.dataset.scope;
  let target =
    scope === 'page'
      ? editor
      : scope === 'block'
        ? editor.blocks[active]
        : scope === 'category'
          ? categoryEdit
          : scope === 'category-design'
            ? categoryDesignEdit
            : scope === 'price'
              ? priceEdit
              : scope === 'settings'
                ? settingsEdit
                : scope === 'catalog'
                  ? catalogEdit
                  : scope === 'global-block'
                    ? globalEdit?.block
                    : scope === 'global-meta'
                      ? globalEdit
                      : null;
  if (!target) return;
  if (el.dataset.price) {
    target.priceIds = el.checked
      ? [...new Set([...target.priceIds, el.dataset.price])]
      : target.priceIds.filter((x) => x !== el.dataset.price);
    if (scope === 'global-block') markDirty();
    else touch();
    return;
  }
  const item = el.closest('[data-item]');
  if (item) target = target.items[Number(item.dataset.item)];
  const key = el.dataset.field;
  if ((key === 'title' || key === 'text') && target[key + 'Marks']) canvasText(target, key, el.value);
  else target[key] = el.type === 'checkbox' ? el.checked : key === 'columns' ? Number(el.value) : el.value;
  if (scope === 'page' || scope === 'block') touch(el.matches('textarea,input[type=text]') ? el : null);
  if (scope === 'global-block' || scope === 'global-meta' || scope === 'settings') markDirty();
});
root.addEventListener('change', (ev) => {
  if (ev.target.id === 'filter') {
    filter = ev.target.value;
    paintResults();
  }
  if (ev.target.id === 'catalog-filter') {
    catalogFilter = ev.target.value;
    render();
  }
});
root.addEventListener('dragstart', (e) => {
  const row = e.target.closest('.outline-row');
  if (row) {
    drag = Number(row.dataset.index);
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/plain', String(drag));
  }
});
root.addEventListener('dragover', (e) => {
  const row = e.target.closest('.outline-row');
  if (row && drag >= 0) {
    e.preventDefault();
    if (Number(row.dataset.index) !== drag) showInsertion(row, afterCenter(row, e));
  }
});
root.addEventListener('drop', (e) => {
  const row = e.target.closest('.outline-row');
  if (row && drag >= 0) {
    e.preventDefault();
    row.classList.remove('insert-before', 'insert-after');
    moveRelative(drag, Number(row.dataset.index), afterCenter(row, e));
    drag = -1;
  }
});
root.addEventListener('dragleave', (e) => {
  const row = e.target.closest('.outline-row');
  if (row && !row.contains(e.relatedTarget)) row.classList.remove('insert-before', 'insert-after');
});
root.addEventListener('dragend', () => {
  drag = -1;
  root
    .querySelectorAll('.insert-before,.insert-after')
    .forEach((row) => row.classList.remove('insert-before', 'insert-after'));
});
