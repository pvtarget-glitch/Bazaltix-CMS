registerAction(['bulk-seo'], async () => {
  if (
    bulkSelected.size &&
    confirm('Изменить SEO выбранных черновиков? На сайте изменения появятся только после публикации.')
  ) {
    await mutate('category-seo', bulkCategory, {
      ids: [...bulkSelected],
      suffix: bulkSuffix,
      description: bulkDescription,
      overwrite: bulkOverwrite,
    });
    notice = 'SEO сохранено в черновиках.';
    render();
  }
});
registerAction(['new-page'], async () => {
  openEditor();
  tab = 'settings';
  render();
});
registerAction(['edit-seo'], async ({ id }) => {
  if (guard()) {
    const row = get(state.pages, id);
    if (!row) throw Error('Страница не найдена.');
    openEditor(row);
    tab = 'settings';
    render();
  }
});
registerAction(['edit'], async ({ id }) => {
  openEditor(get(state.pages, id));
});
registerAction(['copy'], async ({ id }) => {
  openEditor(get(state.pages, id), true);
  tab = 'settings';
  render();
});
registerAction(['delete-page'], async ({ id }) => {
  if (confirm('Переместить страницу в корзину? Она исчезнет с сайта и из меню.')) {
    await mutate('page-delete', id, {});
    menuStarted = false;
    notice = 'Страница перемещена в корзину.';
    render();
  }
});
registerAction(['trash-prev'], async () => {
  trashPageIndex--;
  render();
});
registerAction(['trash-next'], async () => {
  trashPageIndex++;
  render();
});
registerAction(['trash-restore'], async ({ id }) => {
  const original = get(state.trash, id);
  if (!original) throw Error('Страница не найдена.');
  const chosen = prompt(
    'Адрес страницы (slug). Оставьте прежний или укажите новый, если адрес занят.',
    original.draft.slug,
  );
  if (chosen === null) return;
  const value = chosen.trim();
  await mutate('page-restore', id, value === original.draft.slug ? {} : { slug: value });
  notice = 'Восстановлен черновик. Проверьте страницу, затем опубликуйте и настройте меню.';
  render();
});
registerAction(['trash-purge'], async ({ id }) => {
  if (confirm('Удалить без возможности восстановления?')) {
    await mutate('page-purge', id, {});
    notice = 'Страница окончательно удалена.';
    render();
  }
});
registerAction(['search-section'], async ({ el }) => {
  go(el.dataset.view);
});
registerAction(['tab'], async ({ el, id }) => {
  const next = el.dataset.tab;
  if (next === 'history' && record) {
    record.history = (await api('history', { kind: 'pages', id: record.id })).history;
  }
  tab = next;
  render();
});
registerAction(['save', 'publish'], async ({ a }) => {
  await savePage(a === 'publish');
});
registerAction(['unpublish'], async ({ id }) => {
  if (confirm('Снять опубликованную страницу?')) {
    await mutate('page-unpublish', record.id, {});
    record = get(state.pages, record.id);
    if (tab === 'history') record.history = (await api('history', { kind: 'pages', id: record.id })).history;
    render();
  }
});
