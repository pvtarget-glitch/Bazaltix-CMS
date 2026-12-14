function markMenuDirty() {
  menuDirty = true;
  markDirty();
}
function updateMenuDirty() {
  dirty = menuDirty || treeDrafts.size > 0;
  const el = document.querySelector('#dirty-indicator');
  if (el) el.hidden = !dirty;
}
function resetMenuDrafts() {
  menuStarted = false;
  menuDraft = null;
  menuDirty = false;
  treeDrafts.clear();
}
function captureTree(el) {
  const tree = el.closest('[data-category-tree]');
  if (!tree) return;
  treeDrafts.set(tree.dataset.categoryTree, readTreeNode(tree.querySelector('.generated-node')));
  markDirty();
}

function menuView() {
  if (!menuStarted) {
    menuDraft = clone(state.menu);
    menuStarted = true;
  }
  const options = state.pages.map((r) => [r.id, r.draft.title + (r.published ? '' : ' (черновик)')]);
  const line = (r, i, k = -1) =>
    `<div class="menu-edit-row" data-menu-index="${i}" data-menu-child="${k}">${select('Страница', 'page', r.page, options)}${field('Подпись (пусто — название страницы)', 'label', r.label)}<div class="actions">${k < 0 ? button('menu-up', '↑', '', `data-index="${i}"`) + button('menu-child', '+ Подпункт', '', `data-index="${i}"`) + button('menu-remove', 'Удалить', 'danger', `data-index="${i}"`) : button('menu-child-up', '↑', '', `data-index="${i}" data-child="${k}"`) + button('menu-child-remove', 'Удалить', 'danger', `data-index="${i}" data-child="${k}"`)}</div></div>`;
  return (
    pageHeader(
      'Главное меню',
      'Общее меню и деревья категорий настраиваются отдельно. Черновики и скрытые категории не выводятся.',
      button('menu-save', 'Сохранить меню', 'primary'),
    ) +
    `<div class="panel"><div class="actions">${button('menu-auto', 'Автоматическое', menuDraft === null ? 'selected' : '')}${button('menu-custom', 'Создать из текущих страниц', menuDraft !== null ? 'selected' : '')}</div>${menuDraft === null ? '<p>Используются настройки отображения страниц, кроме категорий с отдельным деревом.</p>' : menuDraft.map((r, i) => `<div class="item-editor">${line(r, i)}<div class="menu-edit-children">${r.children.map((c, k) => line(c, i, k)).join('')}</div></div>`).join('') + button('menu-add', '+ Пункт меню', 'primary')}</div>` +
    categoryMenuView()
  );
}
function categoryMenuView() {
  return `<section class="panel generated-menu"><h2>Деревья категорий</h2><p class="muted">Новые деревья выключены целиком. Включите корень после проверки; дочерние пункты появятся только для опубликованных страниц включённой категории. Отдельные ручные ссылки в общем меню не меняются.</p>${state.categories
    .map((cat) => {
      const tree = get(state.categoryMenus, cat.id);
      if (!tree)
        return `<div class="item-editor"><div class="item-row"><div><strong>${esc(cat.title)}</strong><small>Старое меню не изменено</small></div>${button('category-menu-generate', 'Создать выключенное дерево', '', `data-id="${cat.id}"`)}</div></div>`;
      const count = (n) => 1 + n.children.reduce((sum, c) => sum + count(c), 0);
      const node = (n, depth = 0) => {
        const page = get(state.pages, n.page);
        return `<div class="generated-node" data-node="${esc(n.page)}"><div class="generated-node-row"><label class="check"><input type="checkbox" class="node-enabled" ${n.enabled ? 'checked' : ''}> ${depth === 0 ? 'Включить дерево' : 'Показывать пункт'}</label><div><strong>${esc(page?.draft.title || 'Страница удалена')}</strong><small>${esc(page ? path(page.draft) : '')} · ${page?.published ? 'Опубликована' : 'Черновик'}</small></div><label>Подпись<input class="node-label" value="${esc(n.label)}" placeholder="Название страницы" maxlength="160"></label>${depth ? `<div class="actions">${button('tree-up', '↑', '', 'aria-label="Переместить выше"')}${button('tree-down', '↓', '', 'aria-label="Переместить ниже"')}</div>` : ''}</div><div class="generated-children">${n.children.map((c) => node(c, depth + 1)).join('')}</div></div>`;
      };
      return `<article class="item-editor" data-category-tree="${cat.id}"><div class="item-row"><div><strong>${esc(cat.title)}</strong><small>${tree.root.enabled ? 'Дерево включено' : 'Дерево скрыто до проверки'} · ${count(tree.root)} пунктов · ${cat.enabled ? 'Категория включена' : 'Категория скрыта'}</small></div>${button('category-menu-sync', 'Добавить недостающие', '', 'data-id="' + cat.id + '"')}</div>${node(treeDrafts.get(cat.id) || tree.root)}<div class="actions">${button('category-menu-save', 'Сохранить дерево', 'primary', `data-id="${cat.id}"`)}</div></article>`;
    })
    .join('')}</section>`;
}
function readTreeNode(el) {
  return {
    page: el.dataset.node,
    label: el.querySelector(':scope > .generated-node-row .node-label').value,
    enabled: el.querySelector(':scope > .generated-node-row .node-enabled').checked,
    children: Array.from(el.querySelector(':scope > .generated-children').children, readTreeNode),
  };
}
function captureMainMenu(ev) {
  const el = ev.target,
    row = el.closest('[data-menu-index]');
  if (!row || !el.dataset.field || !menuDraft) return;
  const r = menuDraft[Number(row.dataset.menuIndex)],
    k = Number(row.dataset.menuChild);
  (k < 0 ? r : r.children[k])[el.dataset.field] = el.value;
  markMenuDirty();
}
root.addEventListener('input', captureMainMenu);
root.addEventListener('change', captureMainMenu);
root.addEventListener('input', (ev) => {
  if (ev.target.matches('.node-label,.node-enabled')) captureTree(ev.target);
});
root.addEventListener('change', (ev) => {
  if (ev.target.matches('.node-label,.node-enabled')) captureTree(ev.target);
});
