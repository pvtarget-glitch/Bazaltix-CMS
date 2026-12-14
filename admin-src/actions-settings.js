registerAction(['backup-check'], async () => {
  const f = document.querySelector('#restore-file').files[0];
  if (!f) throw Error('Выберите ZIP.');
  const form = new FormData();
  form.append('backup', f);
  const r = await api('backup-check', form);
  document.querySelector('#backup-check-result').textContent =
    `Проверка пройдена: страниц ${r.checked.pages}, категорий ${r.checked.categories}, изображений ${r.checked.media}. Сайт не изменён.`;
});
registerAction(['restore-backup'], async () => {
  const f = document.querySelector('#restore-file').files[0];
  if (!f) throw Error('Выберите ZIP.');
  if (
    !confirm(
      'Содержимое сайта будет заменено. Пароль останется прежним, индексация отключится. Вы сохранили текущую копию?',
    )
  )
    return;
  const form = new FormData();
  form.append('backup', f);
  state = (await api('restore', form)).state;
  releaseReport = null;
  resetMenuDrafts();
  catalogEdit = null;
  settingsEdit = null;
  categoryEdit = null;
  priceEdit = null;
  filter = '';
  notice = 'Копия восстановлена. Проверьте содержимое и разрешите индексацию в настройках.';
  render();
});
registerAction(['slot-move'], async ({ el }) => {
  const k = el.dataset.key;
  const a = settingsEdit[k].split(',');
  const i = Number(el.dataset.index),
    j = i + Number(el.dataset.delta);
  if (j >= 0 && j < a.length) {
    [a[i], a[j]] = [a[j], a[i]];
    settingsEdit[k] = a.join(',');
    dirty = true;
    render();
  }
});
registerAction(['theme-save-custom'], async () => {
  const title = prompt('Название темы оформления');
  if (!title?.trim()) return;
  const defaults = Object.fromEntries(
    [...Object.keys(studioOptions), ...Object.keys(lookOptions)].map((k) => [
      k,
      k === 'autoInk' ? 'off' : 'classic',
    ]),
  );
  await mutate('theme-save', '', { title, design: { ...defaults, ...settingsEdit } });
  notice = 'Тема сохранена. Настройки сайта не изменены.';
  render();
});
registerAction(['theme-apply-custom'], async ({ id }) => {
  Object.assign(settingsEdit, clone(get(state.designThemes, id).design));
  dirty = true;
  render();
});
registerAction(['theme-delete-custom'], async ({ id }) => {
  if (confirm('Удалить сохранённую тему? Оформление сайта не изменится.')) {
    await mutate('theme-delete', id, {});
    render();
  }
});
registerAction(['theme'], async ({ el }) => {
  settingsEdit.theme = el.dataset.theme;
  settingsEdit.accent = el.dataset.color;
  dirty = true;
  render();
});
registerAction(['save-settings'], async () => {
  await mutate('settings', '', settingsEdit);
  settingsEdit = null;
  dirty = false;
  notice = 'Настройки сохранены.';
  render();
});
registerAction(['media-counts'], async () => {
  mediaUsageFailed = false;
  await loadMediaCounts();
});
registerAction(['media-filter'], async () => {
  mediaFilter = document.querySelector('#media-search').value;
  mediaFolder = document.querySelector('#media-folder').value;
  mediaUse = document.querySelector('#media-use').value;
  render();
});
registerAction(['media-save'], async ({ el, id }) => {
  const panel = el.closest('[data-media-id]');
  await mutate('media-save', id, {
    title: panel.querySelector('.media-title').value,
    folder: panel.querySelector('.media-folder-name').value,
  });
  notice = 'Сохранено.';
  render();
});
registerAction(['redirect-add'],async()=>{
 const to=root.querySelector('#redirect-to').value;
 const from=root.querySelector('#redirect-from').value.trim();
 await mutate('redirect-add',to,{from});
 notice='Перенаправление добавлено.';
 render();
});
registerAction(['redirect-delete'], async ({ el }) => {
  await mutate('redirect-delete', '', { from: el.dataset.from });
  notice = 'Перенаправление удалено.';
  render();
});
registerAction(['upload'], async () => {
  const files = Array.from(document.querySelector('#media-file').files);
  if (!files.length || files.length > 20) throw Error('Выберите от 1 до 20 изображений.');
  const folder = document.querySelector('#upload-folder').value.trim();
  if (new TextEncoder().encode(folder).length > 100) throw Error('Сократите название папки.');
  let count = 0;
  try {
    for (const file of files) {
      flash('Загрузка ' + (count + 1) + ' из ' + files.length + ' · ' + file.name);
      const data = new FormData();
      data.append('image', file);
      data.append('folder', folder);
      const r = await api('upload', data);
      state = r.state;
      count++;
    }
  } catch (err) {
    if (count) {
      mediaFolder = folder;
      mediaFilter = '';
      mediaUse = '';
      render();
    }
    throw Error(
      'Загружено ' +
        count +
        ' из ' +
        files.length +
        '. Остановка на файле «' +
        files[count].name +
        '». ' +
        err.message,
    );
  }
  mediaFolder = folder;
  mediaFilter = '';
  mediaUse = '';
  mediaUsageFailed = false;
  notice = count === 1 ? 'Изображение загружено.' : 'Загружено изображений — ' + count + '.';
  render();
});
registerAction(['backup'], async ({ a }) => {
  const r = await api('backup', {}, true);
  downloadBlob(await r.blob(), 'bazaltix-cms-backup.zip');
});
