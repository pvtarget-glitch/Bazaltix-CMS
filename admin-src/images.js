function imageBytes(n) {
  if (!Number.isFinite(n)) return '—';
  if (n < 1024) return n + ' Б';
  const big = n >= 1048576;
  return (
    (n / (big ? 1048576 : 1024)).toLocaleString('ru-RU', { maximumFractionDigits: 1 }) +
    (big ? ' МиБ' : ' КиБ')
  );
}
function imageMetrics(s) {
  if (!s) return '';
  const saving = s.bytes ? Math.round((100 * (s.bytes - s.smallBytes)) / s.bytes) : 0;
  const stats = [
    [imageBytes(s.bytes), 'Основные файлы'],
    [imageBytes(s.cacheBytes), 'Кеш копий'],
    [s.copies, 'Копии всех размеров'],
    [saving + ' %', 'Оценка экономии · 480 px'],
  ];
  return (
    '<div class="image-stats">' +
    stats
      .map(([value, label]) => '<div><strong>' + esc(value) + '</strong><small>' + label + '</small></div>')
      .join('') +
    '</div>'
  );
}
function imageDiagnostics(s) {
  if (!s) return '';
  return (
    '<section class="panel"><h2>Изображения</h2>' +
    imageMetrics(s) +
    '<p>WebP ' +
    (s.webp ? 'доступен' : 'недоступен') +
    ' · AVIF ' +
    (s.avif ? 'доступен' : 'недоступен') +
    ' · Копий AVIF — ' +
    s.avifCount +
    ' · Нет файлов — ' +
    s.missing +
    '</p>' +
    '<p class="muted">Для оценки сравниваем объём всех основных файлов с самыми лёгкими копиями шириной 480 пикселей. Если копии нет, учитываем основной файл. Реальный трафик зависит от устройства и страницы.</p>' +
    button('nav', 'Открыть медиатеку', '', 'data-view="media"') +
    '</section>'
  );
}
function imageCard(m) {
  const row = state.images?.rows[m.id];
  if (!state.images) return '';
  if (!row) return '<small>Файл недоступен</small>';
  return (
    '<small>' +
    imageBytes(row.bytes) +
    (row.copies
      ? ' · ' +
        row.formats.map((k) => (k === 'webp' ? 'WebP' : 'AVIF')).join(' + ') +
        ' · ' +
        row.copies +
        ' коп.'
      : row.pending
        ? ' · Можно оптимизировать'
        : ' · Основной файл') +
    '</small>'
  );
}
function imagePanel() {
  const s = state.images?.summary;
  if (!s) return '';
  const noLinks = state.media.filter((m) => !state.mediaUsage[m.path]);
  return (
    '<section class="panel image-overview"><div class="item-row"><h2>Изображения</h2><span class="pill">' +
    (s.webp ? (s.avif ? 'WebP + AVIF' : 'WebP') : 'Нужен GD с WebP') +
    '</span></div>' +
    imageMetrics(s) +
    '<div class="actions">' +
    (isOwner() && s.pending ? button('image-prepare', 'Подготовить копии · ' + s.pending, 'primary') : '') +
    button('image-review', 'Без ссылок · ' + noLinks.length) +
    '<small>Экономия рассчитана для самых лёгких копий шириной 480 пикселей.</small></div></section>'
  );
}
registerAction(['image-review'], () => {
  const unused = state.media.filter((m) => !state.mediaUsage[m.path]);
  const total = unused.reduce((sum, m) => sum + (state.images?.rows[m.id]?.bytes || 0), 0);
  const d = builderDialog(
    'Без ссылок · ' + unused.length,
    '<p>Размер основных файлов — ' +
      imageBytes(total) +
      '. Проверены сохранённые материалы, черновики, товары, история и корзина. Внешние ссылки и несохранённые правки могут использовать эти файлы.</p>' +
      '<div class="image-review"></div><button type="button" class="more-files">Показать ещё</button>',
  );
  let pos = 0;
  const more = d.querySelector('.more-files');
  if (isOwner() && unused.some((m) => state.images?.rows[m.id]?.removable)) {
    const remove = document.createElement('button');
    remove.className = 'danger clean-selected';
    remove.textContent = 'Удалить выбранные';
    remove.disabled = true;
    d.append(remove);
    const selection = () => [...d.querySelectorAll('[data-clean]:checked')].map((el) => el.dataset.clean);
    d.onchange = () => {
      remove.disabled = !selection().length;
    };
    remove.onclick = async () => {
      const ids = selection();
      if ([...root.querySelectorAll('.media-title, .media-folder-name')].some(f=>f.value!==f.defaultValue))
        return alert('Сначала сохраните изменения названий и папок.');
      if (ids.length > 50) return alert('Выберите до 50 файлов.');
      if (
        !ids.length ||
        !confirm(
          'Удалить фотографии и все их копии без возможности отмены? Файлов — ' +
            ids.length +
            '. Проверьте внешние ссылки и сохраните резервную копию.',
        )
      )
        return;
      remove.disabled = true;
      try {
        const result = await api('media-clean', { ids });
        state = result.state;
        diagnostics = releaseReport = null;
        d.close();
        await loadMediaCounts();
        flash(
          result.left
            ? 'Фотографии убраны из медиатеки. Осталось файлов для ручной очистки — ' + result.left
            : 'Удалено фотографий — ' + ids.length,
        );
      } catch (e) {
        remove.disabled = false;
        alert(e.message);
      }
    };
  }
  more.onclick = () => {
    const rows = unused.slice(pos, pos + 24);
    pos += rows.length;
    d.querySelector('.image-review').insertAdjacentHTML(
      'beforeend',
      rows
        .map((m) => {
          const info = state.images?.rows[m.id];
          return (
            '<div><a target="_blank" rel="noopener" href="' +
            esc(m.path) +
            '">' +
            (info ? '<img loading="lazy" src="' + esc(info.thumb) + '" alt="">' : '') +
            '<strong>' +
            esc(m.title) +
            '</strong><small>' +
            esc(m.folder || 'Без папки') +
            ' · ' +
            imageBytes(info?.bytes) +
            '</small></a>' +
            (info?.removable
              ? '<label class="check"><input type="checkbox" data-clean="' + esc(m.id) + '"> Выбрать</label>'
              : '<small>Защищённый файл</small>') +
            '</div>'
          );
        })
        .join(''),
    );
    if (pos >= unused.length) more.remove();
  };
  more.click();
  if (!unused.length) d.querySelector('.image-review').textContent = 'У каждого файла есть ссылки.';
});
registerAction(['image-prepare'], async () => {
  const items = state.media.filter((m) => state.images?.rows[m.id]?.pending);
  if (!items.length || !isOwner()) return;
  const edited = [...document.querySelectorAll('.media-title, .media-folder-name')].find(
    (field) => field.value !== field.defaultValue,
  );
  if (edited) {
    edited.focus();
    flash('', 'Сначала сохраните изменения названий и папок.');
    return;
  }
  const d = builderDialog(
    'Подготовка копий',
    '<p>Обрабатываем по одному файлу. Фотографии и их адреса сохранятся. Готовые копии останутся при остановке.</p><progress class="launch-progress" value="0" max="' +
      items.length +
      '"></progress><p role="status"></p><div class="image-errors"></div>',
  );
  d.querySelector('.dismiss').textContent = 'Остановить';
  let count = 0,
    failed = 0,
    success = 0;
  for (const m of items) {
    if (!d.open) break;
    d.querySelector('[role=status]').textContent = count + 1 + ' из ' + items.length + ' · ' + m.title;
    try {
      await api('image-prepare', { id: m.id });
      success++;
    } catch (e) {
      failed++;
      const line = document.createElement('p');
      line.textContent = m.title + ' — ' + e.message;
      d.querySelector('.image-errors').append(line);
      if (!e.status || e.status === 401 || e.status === 403 || e.status >= 500) break;
    }
    d.querySelector('progress').value = ++count;
  }
  d.querySelector('[role=status]').textContent =
    'Обработано успешно — ' + success + ' из ' + items.length + '. Ошибок — ' + failed + '.';
  d.querySelector('.dismiss').textContent = 'Закрыть';
  if (!failed) d.close();
  diagnostics = null;
  releaseReport = null;
  await loadMediaCounts();
});
