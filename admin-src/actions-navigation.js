registerAction(['menu-auto'], async () => {
  if (menuDirty && !confirm('Заменить несохранённые изменения главного меню?')) return;
  menuDraft = null;
  menuStarted = true;
  markMenuDirty();
  render();
});
registerAction(['menu-custom'], async () => {
  if (menuDirty && !confirm('Заменить несохранённые изменения главного меню?')) return;
  menuDraft = state.pages
    .filter(
      (r) =>
        r.published?.nav &&
        (r.published.category === '' ||
          (r.published.slug === 'obzor' && !get(state.categoryMenus, r.published.category))),
    )
    .map((r) => ({ page: r.id, label: '', children: [] }));
  menuStarted = true;
  markMenuDirty();
  render();
});
registerAction(['menu-add'], async () => {
  menuDraft.push({ page: state.pages[0]?.id || '', label: '', children: [] });
  markMenuDirty();
  render();
});
registerAction(['menu-child'], async ({ i }) => {
  menuDraft[i].children.push({ page: state.pages[0]?.id || '', label: '' });
  markMenuDirty();
  render();
});
registerAction(['menu-remove'], async ({ i }) => {
  menuDraft.splice(i, 1);
  markMenuDirty();
  render();
});
registerAction(['menu-child-remove'], async ({ el, i }) => {
  menuDraft[i].children.splice(Number(el.dataset.child), 1);
  markMenuDirty();
  render();
});
registerAction(['menu-up'], async ({ i }) => {
  if (i > 0) {
    [menuDraft[i - 1], menuDraft[i]] = [menuDraft[i], menuDraft[i - 1]];
    markMenuDirty();
    render();
  }
});
registerAction(['menu-child-up'], async ({ el, i }) => {
  const k = Number(el.dataset.child),
    arr = menuDraft[i].children;
  if (k > 0) {
    [arr[k - 1], arr[k]] = [arr[k], arr[k - 1]];
    markMenuDirty();
    render();
  }
});
registerAction(['category-menu-generate'], async ({ id }) => {
  if (
    confirm(
      'Создать отдельное скрытое дерево? Старые ручные ссылки сохранятся; при необходимости удалите их из общего меню.',
    )
  ) {
    await mutate('category-menu-generate', id, {});
    notice = 'Дерево создано и выключено.';
    render();
  }
});
registerAction(['category-menu-sync'], async ({ id }) => {
  if (
    confirm(
      'Добавить отсутствующие страницы в дерево? Новые пункты будут скрыты. Несохранённые изменения дерева будут потеряны.',
    )
  ) {
    await mutate('category-menu-sync', id, {});
    treeDrafts.delete(id);
    updateMenuDirty();
    notice = 'Недостающие пункты добавлены.';
    render();
  }
});
registerAction(['category-menu-save'], async ({ el, id }) => {
  const tree = el.closest('[data-category-tree]');
  const value = readTreeNode(tree.querySelector('.generated-node'));
  if (
    value.enabled &&
    !get(state.categoryMenus, id).root.enabled &&
    !confirm('Показать дерево в меню для уже опубликованных страниц?')
  )
    return;
  await mutate('category-menu-save', id, { root: value });
  if (!treeDrafts.has(id) || JSON.stringify(treeDrafts.get(id)) === JSON.stringify(value))
    treeDrafts.delete(id);
  updateMenuDirty();
  notice = 'Дерево сохранено.';
  render();
});
registerAction(['tree-up', 'tree-down'], async ({ el }) => {
  const n = el.closest('.generated-node');
  if (el.dataset.action === 'tree-up' && n.previousElementSibling)
    n.parentElement.insertBefore(n, n.previousElementSibling);
  else if (el.dataset.action === 'tree-down' && n.nextElementSibling)
    n.parentElement.insertBefore(n.nextElementSibling, n);
  captureTree(n);
});
registerAction(['menu-save'], async () => {
  const saved = clone(menuDraft);
  await mutate('menu-save', '', { menu: saved });
  if (JSON.stringify(saved) === JSON.stringify(menuDraft)) {
    menuStarted = false;
    menuDirty = false;
  }
  updateMenuDirty();
  notice = 'Меню сохранено.';
  render();
});
