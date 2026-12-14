async function loadMediaCounts() {
  const current = state;
  if (mediaUsagePending === current) return;
  mediaUsagePending = current;
  try {
    const r = await api('media-usage');
    if (state === current) {
      state.mediaUsage = r.usage;
      state.images = r.images;
      if (view === 'media') render();
    }
  } catch (e) {
    if (state === current) {
      mediaUsageFailed = true;
      flash('', e.message);
    }
  } finally {
    if (mediaUsagePending === current) mediaUsagePending = null;
  }
}
function mediaView() {
  if (!state.mediaUsage)
    return (
      pageHeader('Медиатека', 'Подсчёт ссылок, включая историю и корзину.') +
      `<div class="panel">${mediaUsageFailed ? 'Не удалось получить счётчики.' : 'Загрузка счётчиков…'} ${button('media-counts', 'Повторить')}</div>`
    );
  const folders = [...new Set(state.media.map((m) => m.folder || '').filter(Boolean))].sort();
  const matches = state.media.filter(
    (m) =>
      (!mediaUse || (mediaUse === 'used' ? !!state.mediaUsage?.[m.path] : !state.mediaUsage?.[m.path])) &&
      (!mediaFolder || m.folder === mediaFolder) &&
      `${m.title} ${m.folder || ''}`.toLocaleLowerCase().includes(mediaFilter.toLocaleLowerCase()),
  );
  return (
    pageHeader(
      'Медиатека',
      'До 20 изображений за раз. JPEG, PNG или WebP, до 5 МБ каждое.',
      button('library-install', 'Добавить иллюстрации', 'primary'),
    ) +
    imagePanel()+
    `<div class="panel upload-strip"><label>Загрузить фотографии<input type="file" multiple id="media-file" accept="image/jpeg,image/png,image/webp"></label><label>Папка (необязательно)<input id="upload-folder" value="${esc(mediaFolder)}" maxlength="100"></label>${button('upload', 'Загрузить', 'primary')}</div><div class="panel actions"><label>Поиск<input id="media-search" value="${esc(mediaFilter)}"></label><label>Папка<select id="media-folder">${opts([['', 'Все папки'], ...folders.map((f) => [f, f])], mediaFolder)}</select></label>${button('media-filter', 'Найти')}<label>Использование<select id="media-use">${opts(
      [
        ['', 'Все'],
        ['used', 'Используются'],
        ['unused', 'Без ссылок'],
      ],
      mediaUse,
    )}</select></label></div>${mediaTools(folders)}<div class="media-grid">${matches.map((m) => `<div class="panel media" data-media-id="${esc(m.id)}"><label class="check"><input type="checkbox" data-pick="${esc(m.id)}">Выбрать</label><img loading="lazy" src="${esc(state.images?.rows[m.id]?.thumb || m.path)}" alt="" decoding="async"><label>Название<input class="media-title" value="${esc(m.title)}" maxlength="200"></label><label>Папка<input class="media-folder-name" value="${esc(m.folder || '')}" maxlength="100"></label><small>${m.width} × ${m.height} · ${state.mediaUsage?.[m.path] || 0} ссылок (включая историю)</small>${imageCard(m)}${button('media-save', 'Сохранить', '', 'data-id="' + esc(m.id) + '"')}</div>`).join('') || '<p>Изображений нет.</p>'}</div>`
  );
}
function mediaTools(folders) {
  return (
    '<div class="folder-tabs" aria-label="Папки">' +
    ['', ...folders]
      .map(
        (name) =>
          '<button type="button" data-folder-name="' +
          esc(name) +
          '" aria-pressed="' +
          (name === mediaFolder) +
          '">' +
          esc(name || 'Все папки') +
          ' · ' +
          state.media.filter((m) => !name || m.folder === name).length +
          '</button>',
      )
      .join('') +
    '</div><div class="media-tools"><output>Выбрано 0</output><button type="button" data-selection="all">Выбрать все</button><button type="button" data-selection="move" disabled>Переместить</button><button type="button" data-selection="rename" disabled>Переименовать</button></div>'
  );
}
function checkMediaSelection() {
  const n = root.querySelectorAll('[data-pick]:checked').length,
    total = root.querySelectorAll('[data-pick]').length;
  root.querySelector('.media-tools output').textContent = 'Выбрано ' + n + ' из ' + total;
  root.querySelector('[data-selection=all]').textContent = n
    ? 'Снять выбор'
    : total > 100
      ? 'Выбрать первые 100'
      : 'Выбрать все';
  for (const el of root.querySelectorAll('[data-selection]'))
    el.disabled = el.dataset.selection === 'all' ? !total : !n;
}
root.addEventListener('change', (ev) => {
  if (!ev.target.matches('[data-pick]')) return;
  if (root.querySelectorAll('[data-pick]:checked').length > 100) {
    ev.target.checked = false;
    flash('', 'За один раз можно выбрать до 100 изображений.');
  }
  checkMediaSelection();
});
function mediaSelectionDialog(mode) {
  const rows = Array.from(root.querySelectorAll('[data-pick]:checked'), (el) =>
    get(state.media, el.dataset.pick),
  );
  if (!rows.length) return;
  const move = mode === 'move';
  const selection = rows.map(({ id, title, folder }) => ({ id, title, folder: folder || '' }));
  const folders = [...new Set(state.media.map((m) => m.folder).filter(Boolean))];
  const d = builderDialog(
    move ? 'Переместить изображения' : 'Переименовать изображения',
    '<form><p>Выбрано файлов — ' +
      rows.length +
      '. Адреса изображений сохранятся.</p><label>' +
      (move ? 'Папка назначения' : 'Общее название') +
      '<input autocomplete="off" ' +
      (move
        ? 'list="folder-names" placeholder="Без папки"'
        : 'required placeholder="Например, Наши работы"') +
      '></label><datalist id="folder-names">' +
      folders.map((name) => '<option value="' + esc(name) + '"></option>').join('') +
      '</datalist><p class="muted">' +
      (move
        ? 'Введите новую папку или выберите существующую. Пустое поле убирает файлы из папки.'
        : 'Номер добавляется в порядке отображения. Изменятся только названия в медиатеке.') +
      '</p><div class="media-sample"></div><button class="primary">' +
      (move ? 'Переместить' : 'Применить названия') +
      '</button></form>',
  );
  const input = d.querySelector('input'),
    sample = d.querySelector('.media-sample');
  input.oninput = () => {
    input.setCustomValidity('');
    sample.innerHTML = rows
      .slice(0, 3)
      .map(
        (m, i) =>
          '<p>' +
          esc(m.title) +
          ' → <strong>' +
          esc(
            move
              ? input.value.trim() || 'Без папки'
              : (input.value.trim() || 'Наши работы') + ' ' + String(i + 1).padStart(2, '0'),
          ) +
          '</strong></p>',
      )
      .join('');
  };
  input.oninput();
  input.focus();
  d.querySelector('form').onsubmit = async (ev) => {
    ev.preventDefault();
    if (busy) return;
    const value = input.value.trim();
    if ((!move && !value) || new TextEncoder().encode(value).length > (move ? 100 : 160)) {
      input.setCustomValidity('Введите короткое название' + (move ? ' папки' : '') + '.');
      input.reportValidity();
      return;
    }
    d.close();
    busy = true;
    try {
      await mutate('media-save', '', { selection, mode, value });
      if (move) mediaFolder = value;
      mediaFilter = '';
      mediaUse = '';
      mediaUsageFailed = false;
      notice = (move ? 'Перемещено изображений — ' : 'Переименовано изображений — ') + selection.length + '.';
      render();
    } catch (err) {
      flash('', err.message);
    } finally {
      busy = false;
    }
  };
}
root.addEventListener('click', (ev) => {
  const btn = ev.target.closest('[data-folder-name],[data-selection]');
  if (!btn || busy || view !== 'media') return;
  if (btn.hasAttribute('data-folder-name')) {
    mediaFolder = btn.dataset.folderName;
    mediaFilter = '';
    mediaUse = '';
    render();
    return;
  }
  if (btn.dataset.selection === 'all') {
    const select = !root.querySelector('[data-pick]:checked');
    root.querySelectorAll('[data-pick]').forEach((el, i) => (el.checked = select && i < 100));
    checkMediaSelection();
    return;
  }
  mediaSelectionDialog(btn.dataset.selection);
});
