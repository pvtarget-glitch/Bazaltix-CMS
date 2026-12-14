registerAction(['install-kit'], async ({ el }) => {
  if (
    confirm(
      'Создать 17 новых черновиков, справочники и скрытое дерево меню? Существующие страницы не изменятся.',
    )
  ) {
    await mutate('kit-install', '', { kit: el.dataset.kit });
    notice = 'Комплект создан. Проверьте страницы и опубликуйте их, затем включите дерево в разделе «Меню».';
    render();
  }
});
registerAction(['new-category'], async () => {
  categoryEdit = { title: '', slug: '', description: '', enabled: true };
  render();
});
registerAction(['edit-category'], async ({ id }) => {
  categoryEdit = clone(get(state.categories, id));
  render();
});
registerAction(['save-category'], async () => {
  await mutate('category-save', categoryEdit.id || '', categoryEdit);
  categoryEdit = null;
  notice = 'Категория сохранена. Проверьте её дерево в разделе «Меню».';
  render();
});
registerAction(['delete-category'], async ({ id }) => {
  if (confirm('Удалить категорию?')) {
    await mutate('category-delete', id, {});
    render();
  }
});
registerAction(['category-design-open'], async ({ id }) => {
  categoryDesignEdit = { id, ...clone(get(state.categories, id).design || {}) };
  categoryEdit = null;
  render();
});
registerAction(['category-design-save'], async () => {
  await mutate('category-design', categoryDesignEdit.id, categoryDesignEdit);
  categoryDesignEdit = null;
  notice = 'Оформление категории сохранено.';
  render();
});
registerAction(['category-design-reset'], async () => {
  await mutate('category-design', categoryDesignEdit.id, {});
  categoryDesignEdit = null;
  notice = 'Категория наследует общий дизайн.';
  render();
});
registerAction(['new-price'], async () => {
  priceEdit = { title: '', price: '', note: '', category: '' };
  render();
});
registerAction(['edit-price'], async ({ id }) => {
  priceEdit = clone(get(state.prices, id));
  render();
});
registerAction(['save-price'], async () => {
  await mutate('price-save', priceEdit.id || '', priceEdit);
  priceEdit = null;
  notice = 'Прайс обновлён.';
  render();
});
registerAction(['delete-price'], async ({ id }) => {
  if (confirm('Удалить позицию со всех страниц?')) {
    await mutate('price-delete', id, {});
    render();
  }
});
registerAction(['catalog-new'], async () => {
  catalogEdit = {
    type: catalogFilter || 'cards',
    category: '',
    title: '',
    text: '',
    link: '',
    image: '',
    alt: '',
  };
  render();
});
registerAction(['catalog-page'], async ({ id }) => {
  const entry = get(state.catalog, id);
  const slug = prompt('Адрес новой страницы латиницей (например remont-lg)');
  if (!slug) return;
  const before = new Set(state.pages.map((x) => x.id));
  await mutate('catalog-page', id, { slug });
  openEditor(state.pages.find((x) => !before.has(x.id)));
  notice = 'Черновик создан. Ссылка из справочника появится после публикации.';
  render();
});
registerAction(['catalog-edit'], async ({ id }) => {
  catalogEdit = clone(get(state.catalog, id));
  render();
});
registerAction(['catalog-save'], async () => {
  await mutate('catalog-save', catalogEdit.id || '', catalogEdit);
  catalogEdit = null;
  notice = 'Справочник сохранён.';
  render();
});
registerAction(['catalog-delete'], async ({ id }) => {
  if (confirm('Удалить запись со всех связанных страниц?')) {
    await mutate('catalog-delete', id, {});
    render();
  }
});
