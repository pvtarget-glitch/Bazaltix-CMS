registerAction(['library-install'], async () => {
  await mutate('library-install', '', {});
  mediaFolder = 'Иллюстрации сервиса';
  mediaFilter = '';
  mediaUse = '';
  notice = 'Библиотека иллюстраций добавлена.';
  render();
});
registerAction(['global-new'], async ({ id }) => {
  if (guard()) {
    globalEdit = { id: '', title: '', block: defaults(document.querySelector('#global-type').value) };
    dirty = false;
    render();
  }
});
registerAction(['global-edit'], async ({ id }) => {
  if (guard()) {
    const g = get(state.globalBlocks, id);
    g.history = (await api('history', { kind: 'globalBlocks', id: g.id })).history;
    globalEdit = { id: g.id, title: g.title, block: clone(g.draft) };
    dirty = false;
    render();
  }
});
registerAction(['global-history'], async ({ el }) => {
  const h = get(state.globalBlocks, globalEdit.id)?.history?.[Number(el.dataset.index)];
  if (h && confirm('Загрузить версию в редактор? Она не будет опубликована автоматически.')) {
    globalEdit.title = h.title;
    globalEdit.block = clone(h.block);
    dirty = true;
    render();
  }
});
registerAction(['global-save', 'global-publish'], async ({ a, id }) => {
  const publish = a === 'global-publish';
  if (publish && !confirm('Опубликовать изменения общего блока на всех связанных страницах?')) return;
  const before = new Set(state.globalBlocks.map((g) => g.id));
  await mutate(a, globalEdit.id, { title: globalEdit.title, block: globalEdit.block });
  const g = globalEdit.id
    ? get(state.globalBlocks, globalEdit.id)
    : state.globalBlocks.find((g) => !before.has(g.id));
  globalEdit = { id: g.id, title: g.title, block: clone(g.draft) };
  g.history = (await api('history', { kind: 'globalBlocks', id: g.id })).history;
  dirty = false;
  notice = publish ? 'Общий блок опубликован.' : 'Черновик общего блока сохранён.';
  render();
});
registerAction(['make-global'], async () => {
  const b = editor.blocks[active];
  const title = prompt('Название общего блока', b.title || blockTypeName(b.type));
  if (!title) return;
  const before = new Set(state.globalBlocks.map((g) => g.id));
  await mutate('global-save', '', { title, block: b });
  notice =
    'Общий блок сохранён в библиотеке как черновик. Опубликуйте его, затем вставьте на нужные страницы.';
  render();
});
registerAction(['insert-global'], async ({ id }) => {
  const g = get(state.globalBlocks, document.querySelector('#global-choice').value);
  if (g?.published) {
    editor.blocks.push({ ...clone(g.published), id: uid(), globalId: g.id, visible: true });
    active = editor.blocks.length - 1;
    touch();
    render();
  }
});
registerAction(['detach-global'], async ({ id }) => {
  const b = editor.blocks[active],
    g = get(state.globalBlocks, b.globalId);
  if (!g?.published) throw Error('Общий блок ещё не опубликован.');
  editor.blocks[active] = { ...clone(g.published), id: b.id, visible: b.visible };
  touch();
  render();
});
registerAction(['bulk-open'], async ({ id }) => {
  if (guard()) {
    bulkCategory = id;
    bulkSelected = new Set(
      state.pages.filter((r) => r.draft.category === id && !r.published).map((r) => r.id),
    );
    bulkSuffix = '';
    bulkDescription = '';
    bulkOverwrite = false;
    view = 'bulk';
    dirty = false;
    render();
  }
});
registerAction(['bulk-all'], async () => {
  bulkSelected = new Set(state.pages.filter((r) => r.draft.category === bulkCategory).map((r) => r.id));
  render();
});
registerAction(['bulk-none'], async () => {
  bulkSelected.clear();
  render();
});
registerAction(['bulk-publish'], async () => {
  if (
    bulkSelected.size &&
    confirm(
      'Опубликовать выбранные ' +
        bulkSelected.size +
        ' страниц, включая сохранённые правки? Меню и категория не изменятся.',
    )
  ) {
    await mutate('category-publish', bulkCategory, { ids: [...bulkSelected] });
    notice = 'Выбранные страницы опубликованы. Видимость меню не изменена.';
    render();
  }
});
