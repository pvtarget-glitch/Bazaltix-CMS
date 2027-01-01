const revisionLabels = {
  titleMarks:"Выделение заголовка",textMarks:"Выделение текста",buttonHref:"Переход по кнопке",padTop:"Отступ сверху",padBottom:"Отступ снизу",
  maxBody: 'Ширина содержимого',
  minHeight: 'Высота',
  tileGap: 'Расстояние',
  fill: 'Свой фон',
  phonePad: 'Отступы на телефоне',
  phoneHeight: 'Высота на телефоне',
  phoneAlign: 'Выравнивание на телефоне',
  phoneCols: 'Колонки на телефоне',
  phoneTitle: 'Заголовок на телефоне',
  title: 'Заголовок',
  slug: 'Адрес',
  noindex:'Запрет индексации',
  seo: 'SEO-заголовок',
  shareTitle:'Заголовок ссылки',shareDescription:'Описание ссылки',shareImage:'Обложка ссылки',
  description: 'Описание',
  category: 'Категория',
  nav: 'В меню',
  text: 'Текст',
  type: 'Тип',
  image: 'Изображение',
  alt: 'Описание изображения',
  items: 'Элементы',
  link: 'Ссылка',
  visible: 'Видимость',
  priceIds: 'Цены',
  globalId: 'Общий блок',
  bg: 'Фон',
  width: 'Ширина',
  columns: 'Колонки',
  spacing: 'Отступы',
  variant: 'Стиль',
  layout: 'Макет',
  buttonLabel: 'Надпись кнопки',
  catalog: 'Справочник',
  catalogCategory: 'Категория справочника',
  titleSize: 'Размер заголовка',
  textSize: 'Размер текста',
  textAlign: 'Выравнивание',
  titleColor: 'Цвет заголовка',
  textColor: 'Цвет текста',
  formsId: 'ID Bazaltix Forms',
  formName: 'Имя в форме',
  formMessage: 'Сообщение в форме',
  heroArt: 'Иллюстрация',
};
function revisionPanel() {
  const rows = record?.history || [];
  return `<section class="panel"><h2>Последние 15 редакций</h2>
 ${
   rows.length
     ? rows
         .map(
           (
             h,
             i,
           ) => `<div class="item-row"><span>${esc(new Date(h.at).toLocaleString('ru-RU'))} · ${esc(h.page.title)}${h.updatedBy ? ' · ' + esc(h.updatedBy) : ''}</span><div class="actions">
 ${button('compare-version', 'Сравнить', '', 'data-index="' + i + '"')}${button('history-restore', 'В редактор', '', 'data-index="' + i + '"')}</div></div>`,
         )
         .join('')
     : '<p>История пока пуста.</p>'
 }
 <div id="version-detail"></div></section>`;
}
function revisionValue(key, value) {
  if (value == null || value === '') return '—';
  if (typeof value === 'boolean') return value ? 'Да' : 'Нет';
  if (key === 'type') return types[value] || value;
  if (['category', 'catalogCategory'].includes(key)) return get(state.categories, value)?.title || value;
  if (key === 'priceIds' && Array.isArray(value))
    return value.map((id) => get(state.prices, id)?.title || id).join(', ');
  if (Array.isArray(value))
    return value.map((row, i) => [i + 1, ...Object.values(row).filter(Boolean)].join(' · ')).join('\n');
  return String(value);
}
function revisionFields(before = {}, after = {}) {
  return [...new Set([...Object.keys(before), ...Object.keys(after)])]
    .filter(
      (key) => !['blocks', 'id'].includes(key) && JSON.stringify(before[key]) !== JSON.stringify(after[key]),
    )
    .map(
      (key) =>
        `<div class="revision-pair"><strong>${esc(revisionLabels[key] || key)}</strong><div><small>В редакции</small>${esc(revisionValue(key, before[key]))}</div><div><small>Сейчас</small>${esc(revisionValue(key, after[key]))}</div></div>`,
    )
    .join('');
}
registerAction(['compare-version'], ({ i }) => {
  const before = record.history[i].page;
  const pairs = revisionFields(before, editor);
  const changes = [];
  const ids = new Set([...before.blocks, ...editor.blocks].map((b) => b.id));
  for (const id of ids) {
    const was = before.blocks.findIndex((b) => b.id === id),
      now = editor.blocks.findIndex((b) => b.id === id);
    const old = before.blocks[was],
      current = editor.blocks[now];
    const fields = revisionFields(old, current);
    if (!fields && was === now) continue;
    const label = !old
      ? 'Добавлен'
      : !current
        ? 'Удалён'
        : was !== now
          ? `Перемещён · ${was + 1} → ${now + 1}`
          : 'Изменён';
    const block = old || current;
    const restore =
      old && fields
        ? button(
            'restore-block',
            current ? 'Вернуть содержимое' : 'Вернуть блок',
            '',
            'data-index="' + i + '" data-block="' + was + '"',
          )
        : '';
    changes.push(
      `<article><div class="item-row"><strong>${label} · ${esc(types[block.type] || block.type)} · ${esc(block.title || 'Без заголовка')}</strong>${restore}</div>${fields}</article>`,
    );
  }
  const target = root.querySelector('#version-detail');
  target.innerHTML = `<h3>Редакция от ${esc(new Date(record.history[i].at).toLocaleString('ru-RU'))} и текущий текст</h3>${pairs + changes.join('') || '<p>Различий нет.</p>'}`;
  target.scrollIntoView({ block: 'start' });
});
registerAction(['restore-block'], ({ i, el }) => {
  const index = Number(el.dataset.block),
    block = clone(record.history[i].page.blocks[index]);
  const current = editor.blocks.findIndex((b) => b.id === block.id);
  if (current < 0 && !canAddBlock()) return;
  if (!confirm('Вернуть только этот блок в черновик? Остальные блоки сохранятся.')) return;
  active = current < 0 ? Math.min(index, editor.blocks.length) : current;
  editor.blocks.splice(active, current < 0 ? 0 : 1, block);
  tab = 'blocks';
  touch();
  render();
  flash('Блок восстановлен. Действие можно отменить.');
});
