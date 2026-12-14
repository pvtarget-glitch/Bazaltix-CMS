registerAction(['add-library'], async ({ el }) => {
  editor.blocks.push(defaults(el.dataset.type));
  active = editor.blocks.length - 1;
  touch();
  render();
});
registerAction(['block-upload'], async () => {
  const f = document.querySelector('#block-file').files[0];
  if (!f) throw Error('Выберите изображение.');
  const data = new FormData();
  data.append('image', f);
  data.append('folder', 'Страницы');
  const r = await api('upload', data);
  state = r.state;
  mediaUsageFailed = false;
  releaseReport = null;
  (view === 'globals' ? globalEdit.block : editor.blocks[active]).image = r.media.path;
  touch();
  render();
});
registerAction(['select-block'], async ({ i }) => {
  active = i;
  render();
  revealSection();
});
registerAction(['add-block'], async () => {
  editor.blocks.push(defaults(document.querySelector('#new-type').value));
  active = editor.blocks.length - 1;
  touch();
  render();
});
registerAction(['move-up'], async () => {
  move(active, active - 1);
});
registerAction(['move-down'], async () => {
  move(active, active + 1);
});
registerAction(['copy-block'], async () => {
  const b = clone(editor.blocks[active]);
  b.id = uid();
  editor.blocks.splice(active + 1, 0, b);
  active++;
  touch();
  render();
});
registerAction(['remove-block'], async () => {
  editor.blocks.splice(active, 1);
  active = Math.max(0, active - 1);
  touch();
  render();
});
registerAction(['add-item'], async () => {
  (view === 'globals' ? globalEdit.block : editor.blocks[active]).items.push({
    title: '',
    text: '',
    image: '',
    alt: '',
    link: '',
  });
  touch();
  render();
});
registerAction(['remove-item'], async ({ i }) => {
  (view === 'globals' ? globalEdit.block : editor.blocks[active]).items.splice(i, 1);
  touch();
  render();
});
registerAction(['screen'], async ({ el }) => {
  screen = el.dataset.screen;
  render();
});
registerAction(['preview'], async () => {
  await refreshPreview();
});
registerAction(['history-restore'], async ({ i }) => {
  if (confirm('Загрузить эту редакцию в черновик?')) {
    editor = clone(record.history[i].page);
    active = 0;
    tab = 'blocks';
    touch();
    render();
  }
});
registerAction(['save-template'], async () => {
  const title = prompt('Название шаблона');
  if (title) {
    await mutate('template-save', '', {
      title,
      page: { ...editor, title: editor.title || title, slug: editor.slug || 'template' },
    });
    flash('Шаблон сохранён.');
  }
});
registerAction(['apply-template'], async ({ id }) => {
  const t = get(allTemplates(), document.querySelector('#template-choice').value);
  if (t && confirm('Заменить текущие блоки шаблоном?')) {
    editor.blocks = clone(t.blocks).map((b) => ({ ...b, id: uid() }));
    active = 0;
    touch();
    render();
  }
});
registerAction(['delete-template'], async ({ id }) => {
  if (confirm('Удалить шаблон?')) {
    await mutate('template-delete', id, {});
    render();
  }
});
