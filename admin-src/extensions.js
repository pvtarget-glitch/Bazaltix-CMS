const extensionLooks = {
  specs: 'Характеристики',
  quotes: 'Отзывы',
  team: 'Команда',
  numbers: 'Цифры',
  timeline: 'Этапы',
  directory: 'Список с поиском',
  accordion: 'Раскрывающиеся строки',
};
function registerBlocks() {
  for (const key of Object.keys(types)) if (key.startsWith('x-')) delete types[key];
  for (const row of state?.extensions || []) {
    types[row.id] = row.manifest.name + (row.enabled ? '' : ' · выключено');
  }
}
function blockTypeName(type) {
  return types[type] || (type.startsWith('x-') ? 'Список · ' + type : type);
}
function extensionLabel(type, key, fallback) {
  if (!type.startsWith('x-')) return fallback;
  return get(state.extensions || [], type)?.manifest.labels?.[key] || fallback;
}
function extensionDefaults(type) {
  if (!type.startsWith('x-')) return {};
  const m = get(state.extensions || [], type)?.manifest;
  return m
    ? { title: m.title, text: m.text, items: m.items.map((i) => ({ ...i, link: '', image: '', alt: '' })) }
    : {};
}
function packageField(kind, label) {
  return (
    '<div class="package-file"><label>' +
    label +
    '<input type="file" id="' +
    kind +
    '-file" accept=".json,application/json"></label>' +
    button('package-load', 'Импортировать', '', 'data-kind="' + kind + '"') +
    '</div>'
  );
}
function packageSummary(row) {
  const m = row.manifest;
  const pages = state.pages.filter((p) =>
    [p.draft, p.published].some((v) => v?.blocks?.some((b) => b.type === row.id)),
  );
  return (
    '<small>Совместимо с CMS ' +
    esc(state.version) +
    (m.minCms ? ' · от ' + esc(m.minCms) : '') +
    (m.maxCms ? ' до ' + esc(m.maxCms) : '') +
    '</small>' +
    '<small>Страниц с блоком · ' +
    pages.length +
    '</small>'
  );
}
function extensionsPanel() {
  const rows = state.extensions || [];
  const available = bundledBlocks.filter((b) => !get(rows, b.id));
  return (
    '<details class="panel packages" id="extensions"><summary>Расширения · ' +
    rows.length +
    '</summary><p>Добавьте новый тип блока в редактор. Готовые блоки сохраняют текст и фотографии при отключении расширения.</p>' +
    (available.length
      ? '<div class="package-file"><label>Готовые блоки<select id="bundled-block">' +
        opts(
          available.map((m) => [m.id, m.name]),
          available[0].id,
        ) +
        '</select></label>' +
        button('extension-example', 'Подключить блок', 'primary') +
        '</div>'
      : '') +
    '<p class="muted">Для обновления выберите JSON с тем же ID и более новой версией. Тексты и фото на страницах останутся, оформление может измениться.</p>' +
    packageField('extension', 'Установка и обновление · JSON') +
    rows
      .map(
        (r) =>
          '<div class="item-row"><div><strong>' +
          esc(r.manifest.name) +
          '</strong><small>' +
          esc(extensionLooks[r.manifest.layout]) +
          ' · ' +
          esc(r.id) +
          ' · v' +
          esc(r.manifest.version) +
          ' · ' +
          (r.enabled ? 'Включено' : 'Выключено') +
          '</small>' +
          packageSummary(r) +
          '</div><div class="actions">' +
          '<button type="button" data-export-block="' +
          esc(r.id) +
          '">Скачать JSON</button>' +
          button('extension-toggle', r.enabled ? 'Выключить' : 'Включить', '', 'data-id="' + r.id + '"') +
          button('extension-remove', 'Удалить', 'danger', 'data-id="' + r.id + '"') +
          '</div></div>',
      )
      .join('') +
    '<small>Список доступен в редакторе страницы → Блоки → Добавить блок. Установка и отключение действуют сразу.</small></details>'
  );
}
async function manageBlock(operation, id, manifest) {
  const current = get(state.extensions || [], id);
  if (operation === 'remove' && !confirm('Удалить расширение? На страницах останется простой список.'))
    return;
  await mutate('extension-change', id || '', { operation, current, manifest });
  render();
  const panel = root.querySelector('#extensions');
  panel.open = true;
  panel.scrollIntoView({ block: 'nearest' });
}
registerAction(['extension-example'], () =>
  manageBlock('install', '', get(bundledBlocks, root.querySelector('#bundled-block').value)),
);
registerAction(['extension-toggle', 'extension-remove'], ({ a, id }) =>
  manageBlock(a === 'extension-remove' ? 'remove' : 'toggle', id),
);
registerAction(['package-load'], async ({ el }) => {
  const kind = el.dataset.kind;
  const f = root.querySelector('#' + kind + '-file').files[0];
  if (!f || f.size > 16384) throw Error('Выберите файл JSON до 16 КиБ.');
  let data;
  try {
    data = JSON.parse(await f.text());
  } catch {
    throw Error('Не удалось прочитать JSON. Проверьте формат файла.');
  }
  if (kind === 'extension') {
    const current = get(state.extensions || [], data?.id);
    if (!current) return manageBlock('install', '', data);
    if (
      !confirm(
        'Обновить «' +
          current.manifest.name +
          '» с ' +
          current.manifest.version +
          ' до ' +
          String(data.version) +
          '? Изменится оформление всех экземпляров.',
      )
    )
      return;
    return manageBlock('upgrade', current.id, data);
  }
  await mutate('theme-import', '', data);
  render();
  root.querySelector('#theme-file').scrollIntoView({ block: 'center' });
  flash('Тема добавлена. Нажмите «Применить», чтобы примерить её.');
});
registerAction(['theme-download'], ({ id }) => {
  const { title, design } = get(state.designThemes, id);
  downloadJson({ format: 'service-cms.theme/1', title, design }, 'bazaltix-cms-theme-' + id + '.json');
});
const sectionLooks = [
  ['Лаконичный', { variant: 'minimal', bg: 'white', spacing: 'compact', textAlign: 'left' }],
  ['Мягкий', { variant: 'soft', bg: 'soft', spacing: 'normal', textAlign: 'left' }],
  ['Акцентный', { variant: 'feature', bg: 'accent', spacing: 'large', textAlign: 'center' }],
  ['Контурный', { variant: 'outline', bg: 'default', spacing: 'normal', textAlign: 'left' }],
];
function sectionLookButtons() {
  return (
    '<div class="section-looks">' +
    sectionLooks.map(([label], i) => button('section-look', label, '', 'data-index="' + i + '"')).join('') +
    '</div>'
  );
}
registerAction(['section-look'], ({ el }) => {
  const b = editor.blocks[active];
  Object.assign(b, sectionLooks[Number(el.dataset.index)][1]);
  for (const key of ['fill', 'textColor', 'titleColor']) delete b[key];
  touch();
  render();
});

root.addEventListener('click', (ev) => {
  const btn = ev.target.closest('[data-export-block]');
  if (!btn || !isOwner()) return;
  const row = get(state.extensions || [], btn.dataset.exportBlock);
  if (!row) return;
  downloadJson(row.manifest, row.id + '-' + row.manifest.version + '.json');
});
