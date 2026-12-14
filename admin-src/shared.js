function sharedPicker() {
  const list = state.globalBlocks.filter((g) => g.published);
  return list.length
    ? `<label>Общий блок<select id="global-choice">${opts(
        list.map((g) => [g.id, g.title]),
        list[0].id,
      )}</select></label>${button('insert-global', '+ Вставить связанный блок')}`
    : '<p class="muted">Опубликуйте общий блок в библиотеке, чтобы вставить его на страницу.</p>';
}
function globalView() {
  return (
    pageHeader('Общие блоки', 'Один блок на многих страницах. Черновики не меняют публичный сайт.') +
    `<div class="panel"><label>Тип нового блока<select id="global-type">${opts(availableBlockTypes(), 'warranty')}</select></label>${button('global-new', '+ Общий блок', 'primary')}${state.globalBlocks.map((g) => `<div class="item-row"><div><strong>${esc(g.title)}</strong><small>${g.published ? (JSON.stringify(g.draft) === JSON.stringify(g.published) ? 'Опубликован' : 'Есть черновик') : 'Черновик'} · ${state.pages.filter((r) => r.published?.blocks.some((b) => b.globalId === g.id)).length} опубликованных страниц</small></div>${button('global-edit', 'Редактировать', '', `data-id="${g.id}"`)}</div>`).join('')}</div>${globalEdit ? `<div class="panel" data-scope="global-meta">${field('Название в библиотеке', 'title', globalEdit.title)}</div><div class="panel" data-scope="global-block"><h2>${esc(blockTypeName(globalEdit.block.type))}</h2>${blockFields(globalEdit.block, true)}</div><div class="panel actions">${button('global-save', 'Сохранить черновик')}${button('global-publish', 'Опубликовать на всех связанных страницах', 'primary')}</div><div class="panel"><h2>История черновиков</h2>${(get(state.globalBlocks, globalEdit.id)?.history || []).map((h, i) => `<div class="item-row"><span>${esc(h.title)} · ${esc(new Date(h.at).toLocaleString('ru-RU'))}</span>${button('global-history', 'В редактор', '', `data-index="${i}"`)}</div>`).join('') || '<p>История пока пуста.</p>'}</div>` : ''}`
  );
}
function bulkView() {
  const cat = get(state.categories, bulkCategory);
  const rows = state.pages.filter((r) => r.draft.category === bulkCategory);
  return (
    pageHeader(
      'Массовые действия: ' + (cat?.title || ''),
      'Выберите проверенные страницы. Публикация не включает категорию или меню.',
      button('nav', '← Категории', '', 'data-view="categories"'),
    ) +
    `<div class="panel"><div class="actions">${button('bulk-all', 'Выбрать все')}${button('bulk-none', 'Снять выбор')}${button('bulk-publish', 'Опубликовать выбранные', 'primary')}</div><p id="bulk-count">Выбрано: ${bulkSelected.size} из ${rows.length}</p>${rows.map((r) => `<label class="check"><input type="checkbox" data-bulk-id="${r.id}" ${bulkSelected.has(r.id) ? 'checked' : ''}> ${esc(r.draft.title)} — ${r.published ? 'Опубликована' : 'Черновик'} <small>${esc(path(r.draft))}</small></label>`).join('')}</div><div class="panel"><h2>SEO для выбранных черновиков</h2><label>Суффикс заголовка<input id="bulk-suffix" value="${esc(bulkSuffix)}" placeholder="Ремонт техники в городе"></label><label>Шаблон описания (переменная {title})<textarea id="bulk-description">${esc(bulkDescription)}</textarea></label><label class="check"><input type="checkbox" id="bulk-overwrite" ${bulkOverwrite ? 'checked' : ''}> Заменить уже заполненные поля</label>${button('bulk-seo', 'Сохранить SEO в черновики')}</div>`
  );
}
root.addEventListener('input', (e) => {
  const el = e.target;
  if (el.dataset.bulkId) {
    if (el.checked) bulkSelected.add(el.dataset.bulkId);
    else bulkSelected.delete(el.dataset.bulkId);
    const n = document.querySelector('#bulk-count');
    if (n)
      n.textContent =
        'Выбрано: ' +
        bulkSelected.size +
        ' из ' +
        state.pages.filter((r) => r.draft.category === bulkCategory).length;
  }
  if (el.id === 'bulk-suffix') bulkSuffix = el.value;
  if (el.id === 'bulk-description') bulkDescription = el.value;
  if (el.id === 'bulk-overwrite') bulkOverwrite = el.checked;
});
