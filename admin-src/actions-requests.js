function crmFields(el) {
  return Object.fromEntries([...el.querySelectorAll('[name]')].map((e) => [e.name, e.value]));
}
root.addEventListener('input', (ev) => {
  const el = ev.target.closest('.crm-edit');
  if (!el) return;
  el.dataset.changed = 'yes';
  dirty = true;
  root.querySelector('#dirty-indicator').hidden = false;
});
root.addEventListener('keydown', (ev) => {
  if (ev.key === 'Enter' && ev.target.matches('#crm-filters input[type=search]')) {
    ev.preventDefault();
    root.querySelector('[data-action=crm-filter]').click();
  }
});
registerAction(
  ['requests-refresh', 'requests-prev', 'requests-next', 'crm-reset', 'crm-filter'],
  async ({ a }) => {
    if (!guard()) return;
    const filters =
      a === 'crm-filter'
        ? crmFields(root.querySelector('#crm-filters'))
        : a === 'crm-reset'
          ? {}
          : crmFilters;
    const page =
      a === 'requests-prev'
        ? Math.max(1, requestPage - 1)
        : a === 'requests-next'
          ? requestPage + 1
          : a === 'requests-refresh'
            ? requestPage
            : 1;
    await loadRequests(filters, page);
  },
);
registerAction(['crm-save'], async ({ id, el }) => {
  const box = el.closest('.crm-edit');
  if (
    [...root.querySelectorAll('.crm-edit[data-changed]')].some((other) => other !== box) &&
    !confirm('Несохранённые изменения в других заявках будут потеряны. Продолжить?')
  )
    return;
  const r = await api('requests-update', {
    ...crmFilters,
    page: requestPage,
    id,
    revision: Number(box.dataset.revision),
    ...crmFields(box),
  });
  showRequests(r, crmFilters);
  flash('Заявка обновлена.');
});
registerAction(['crm-export'], async () => {
  if (!confirm('Скачать все подходящие заявки с контактами клиентов? Храните CSV в закрытом месте.')) return;
  const r = await api('requests-export', crmFields(root.querySelector('#crm-filters')), true);
  downloadBlob(await r.blob(), 'requests-' + new Date().toISOString().slice(0, 10) + '.csv');
});
registerAction(['requests-delete', 'requests-purge'], async ({ a, id, el }) => {
  if (
    !guard() ||
    !confirm(
      a === 'requests-delete'
        ? 'Удалить заявку вместе с историей?'
        : 'Удалить все заявки и историю, включая скрытые фильтрами? Резервные копии нужно обработать отдельно.',
    )
  )
    return;
  await api(a, {
    id,
    revision: a === 'requests-delete' ? Number(el.closest('.crm-card').dataset.revision) : undefined,
  });
  dirty = false;
  root.querySelector('#requests-list').textContent = 'Загрузка…';
  await loadRequests();
});
