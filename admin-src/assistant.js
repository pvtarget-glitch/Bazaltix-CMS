// The assistant never publishes. SEO suggestions enter the ordinary undoable draft.
function seoProposal(page) {
  const result = {};
  function shorten(value, limit, bytes) {
    const chars = Array.from(value.replace(/\s+/gu, ' ').trim());
    const encoder = new TextEncoder();
    let end = Math.min(chars.length, limit);
    while (end && encoder.encode(chars.slice(0, end).join('')).length > bytes) end--;
    let text = chars.slice(0, end).join('');
    if (end < chars.length && chars[end] !== ' ' && text.lastIndexOf(' ') > end * 0.6)
      text = text.slice(0, text.lastIndexOf(' '));
    return text.trim();
  }
  const sample =
    /(?:lorem ipsum|демонстрационный текст|пример описания|ваш (?:заголовок|текст)|введите (?:текст|заголовок)|добавьте описание|замените (?:этот )?текст|example\.com|\{\{)/iu;
  const blocks = page.blocks.filter(
    (b) => b.visible !== false && !b.globalId && !['divider', 'space', 'form'].includes(b.type),
  );
  const useful = (s) => s?.trim() && !sample.test(s);
  const heading = [page.title, ...blocks.map((b) => b.title)].find(useful);
  const intro =
    blocks.map((b) => b.text).find(useful) ||
    blocks
      .flatMap((b) => b.items || [])
      .map((r) => r.text)
      .find(useful);
  if (!page.seo?.trim() && heading) result.seo = shorten(heading, 65, 240);
  if (!page.description?.trim() && intro) result.description = shorten(intro, 165, 500);
  return result;
}
function applySeo() {
  const values = seoProposal(editor);
  if (!Object.keys(values).length) {
    flash('', 'Заполненные поля сохранены. Для подсказок нужны название и текст в видимом блоке.');
    return;
  }
  Object.assign(editor, values);
  touch();
  tab = 'settings';
  render();
  root.querySelector('[data-scope=page] [data-field=' + Object.keys(values)[0] + ']')?.focus();
}
function adviceFocus(note) {
  const b = editor.blocks[note.block];
  tab = b || note.field === 'blocks' ? 'blocks' : 'settings';
  if (b) active = note.block;
  render();
  if (b?.globalId) {
    flash('', 'Содержимое меняется в разделе «Общие блоки». Сначала сохраните черновик страницы.');
    root.querySelector('.properties')?.scrollIntoView({ block: 'center' });
    return;
  }
  if (
    b &&
    ['buttonHref', 'buttonLabel'].includes(note.field) &&
    ['hero', 'call', 'promo', 'contacts'].includes(b.type)
  )
    return canvasLink(b);
  const parent =
    note.item >= 0
      ? root.querySelector('.properties [data-item="' + note.item + '"]')
      : root.querySelector(b ? '.properties' : '[data-scope=page]');
  const el =
    note.field === 'blocks'
      ? root.querySelector('#new-type')
      : parent?.querySelector(
          note.field === 'items' ? '[data-action=add-item]' : '[data-field="' + note.field + '"]',
        );
  for (let p = el; p; p = p.parentElement) if (p.tagName === 'DETAILS') p.open = true;
  (el || parent)?.scrollIntoView({ block: 'center' });
  el?.focus({ preventScroll: true });
}
async function phoneAdvice(html, page, dialog) {
  const frame = document.createElement('iframe');
  frame.className = 'assistant-phone';
  frame.title = 'Проверка ширины страницы';
  frame.setAttribute('sandbox', 'allow-same-origin');
  frame.setAttribute('aria-hidden', 'true');
  frame.tabIndex = -1;
  try {
    await new Promise((resolve, reject) => {
      const timer = setTimeout(() => reject(Error('timeout')), 8000);
      frame.onload = () => {
        clearTimeout(timer);
        resolve();
      };
      frame.srcdoc = html;
      dialog.append(frame);
    });
    const doc = frame.contentDocument,
      w = doc.documentElement.clientWidth;
    if (!w || !doc.body) throw Error('preview');
    const notes = [];
    for (const node of doc.querySelectorAll('[data-edit-block]')) {
      const block = page.blocks.findIndex((b) => b.id === node.dataset.editBlock);
      if (block < 0) continue;
      const overflow = node.scrollWidth > node.clientWidth + 2 || node.getBoundingClientRect().right > w + 2;
      const small = [...node.querySelectorAll('p,a,button')].some(
        (el) =>
          el.clientWidth &&
          el.textContent.trim() &&
          parseFloat(frame.contentWindow.getComputedStyle(el).fontSize) < 12,
      );
      if (overflow || small)
        notes.push({
          block,
          item: -1,
          field: 'text',
          message: overflow
            ? 'На экране 360 пикселей содержимое шире блока. Проверьте длинные слова и отступы.'
            : 'На телефоне встречается текст мельче 12 пикселей. Проверьте размер шрифта.',
        });
    }
    if (!notes.length && doc.documentElement.scrollWidth > w + 2)
      notes.push({
        block: -1,
        item: -1,
        field: 'blocks',
        message:
          'При ширине 360 пикселей есть горизонтальная прокрутка. Проверьте страницу в мобильном режиме.',
      });
    return notes;
  } finally {
    frame.remove();
  }
}
async function checkDraft() {
  const page = clone(editor),
    session = editing;
  const d = builderDialog(
    'Перед публикацией',
    '<div class="advice" role="status">Проверяем содержимое и макет при ширине 360 пикселей…</div>',
  );
  const body = d.querySelector('.advice');
  const notes = [];
  const add = (field, message) => notes.push({ field, message, block: -1, item: -1 });
  if (!page.title.trim()) add('title', 'Введите название страницы.');
  if (page.category && !page.slug.trim()) add('slug', 'Укажите адрес внутри категории.');
  for (const [key, name, max] of [
    ['seo', 'SEO-заголовок', 65],
    ['description', 'Описание для поиска', 170],
  ]) {
    const value = page[key]?.trim();
    if (!value)
      add(key, name + (key === 'seo' ? ' не заполнен. Используется название страницы.' : ' не заполнено.'));
    else if (Array.from(value).length > max) add(key, name + ' длиннее ' + max + ' символов.');
    else if (
      state.pages.some(
        (r) =>
          r.id !== record?.id &&
          r.published &&
          (r.published[key] || (key === 'seo' ? r.published.title : ''))?.trim() === value,
      )
    )
      add(key, name + ' повторяется на другой странице.');
  }
  let status = 'Макет проверен при ширине 360 пикселей.';
  try {
    const result = await api(
      'preview',
      {
        assistant: true,
        id: record?.id || '',
        page: {
          ...page,
          title: page.title.trim() || 'Новая страница',
          slug: page.slug.trim() || (page.category ? 'preview' : ''),
        },
      },
      false,
      true,
    );
    if (!d.open) return;
    notes.push(...result.notes);
    try {
      notes.push(...(await phoneAdvice(result.html, page, d)));
    } catch {
      status = 'Не удалось измерить мобильный макет. Проверьте предпросмотр вручную.';
    }
  } catch (e) {
    status = 'Проверка содержимого и макета не завершена.';
    add('slug', e.message);
  }
  if (!d.open) return;
  if (session !== editing || JSON.stringify(editor) !== JSON.stringify(page)) {
    body.textContent = 'Черновик изменился. Запустите проверку ещё раз.';
    return;
  }
  const seo = seoProposal(page);
  body.innerHTML =
    '<p class="muted">' +
    esc(status) +
    ' Проверка не публикует страницу.</p>' +
    (Object.keys(seo).length
      ? '<section class="seo-sample"><strong>Предложение для поиска</strong>' +
        Object.values(seo)
          .map((v) => '<p>' + esc(v) + '</p>')
          .join('') +
        '<button type="button" class="primary" data-fill>Заполнить пустые поля SEO</button></section>'
      : '') +
    '<h3>' +
    (notes.length ? 'Замечания · ' + notes.length : 'Замечаний по содержимому нет') +
    '</h3>' +
    (notes.length >= 100 ? '<p>Список ограничен. После исправлений повторите проверку.</p>' : '') +
    notes
      .map(
        (n, i) =>
          '<div class="advice-row"><div><strong>' +
          esc(
            n.block < 0
              ? n.field === 'blocks'
                ? 'Макет'
                : 'Настройки страницы'
              : n.block +
                  1 +
                  '. ' +
                  (types[page.blocks[n.block]?.type] || 'Блок') +
                  (n.item >= 0 ? ' · элемент ' + (n.item + 1) : ''),
          ) +
          '</strong><p>' +
          esc(n.message) +
          '</p></div><button type="button" data-fix="' +
          i +
          '">Исправить</button></div>',
      )
      .join('');
  body.onclick = (e) => {
    const btn = e.target.closest('button');
    if (!btn || busy) return;
    d.close();
    if (session !== editing || JSON.stringify(editor) !== JSON.stringify(page))
      return flash('', 'Повторите проверку изменённого черновика.');
    if (btn.hasAttribute('data-fill')) applySeo();
    else adviceFocus(notes[Number(btn.dataset.fix)]);
  };
}
registerAction(['assistant'], checkDraft);
registerAction(['fill-seo'], applySeo);
registerAction(['review-draft'], async ({ id }) => {
  const row = get(state.pages, id);
  if (!row || !guard()) return;
  openEditor(row);
  if (record === row) await checkDraft();
});
