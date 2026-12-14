function updatesView() {
  return (
    pageHeader(
      'Обновления',
      'Проверка версии, резервные копии и возврат к предыдущему выпуску.',
      button('update-refresh', 'Проверить обновления', 'primary'),
    ) + '<div id="release-center" aria-live="polite">Проверяем файлы и хостинг…</div>'
  );
}
async function loadUpdates() {
  const box = root.querySelector('#release-center');
  if (!box) return;
  box.textContent = 'Проверяем файлы и хостинг…';
  try {
    const s = await api('update-status');
    if (!box.isConnected) return;
    const r = s.release;
    delete box.dataset.githubHash;
    if (s.github && r?.signature) box.dataset.githubHash = r.sha256;
    const message =
      s.error ||
      (!r
        ? 'Канал не подключён'
        : s.available
          ? 'Доступна версия ' + r.version
          : 'Новых выпусков в канале нет');
    const canInstall = s.available && s.ready;
    box.innerHTML =
      '<section class="panel update-version"><span class="pill">Установлена ' +
      esc(s.current) +
      (s.github ? '</span> <span class="pill">GitHub · ' + esc(s.github) : '') +
      '</span><h2>' +
      esc(message) +
      '</h2>' +
      (r
        ? '<details open><summary>Изменения в ' +
          esc(r.version) +
          '</summary><p class="release-notes">' +
          esc(r.changes) +
          '</p><small>SHA-256 · ' +
          esc(r.sha256) +
          (r.signature
            ? '</small><small class="update-ok">Подпись Ed25519 подтверждена'
            : '</small><small class="update-warn">Проверяется только SHA-256. Ключ подписи не настроен.') +
          '</small></details>'
        : '<p>Для проверки нужен доверенный список релизов. Администратор хостинга может положить файл release-channel.json в закрытую папку storage или указать HTTPS-адрес канала. Инструкция в docs/install/UPDATES.md.</p>') +
      '</section><div class="update-grid"><section class="panel"><h2>Готовность хостинга</h2>' +
      s.checks
        .map(
          ([label, pass]) =>
            '<div class="item-row"><span>' +
            esc(label) +
            '</span><strong class="' +
            (pass ? 'update-ok' : 'update-warn') +
            '">' +
            (pass ? 'Готово' : 'Проверить') +
            '</strong></div>',
        )
        .join('') +
      '<small>Лимиты PHP для файла и запроса · ' +
      esc(s.upload) +
      ' / ' +
      esc(s.post) +
      '</small></section>' +
      '<section class="panel"><h2>' +
      (s.github ? 'Установка с GitHub' : 'Установка из ZIP') +
      '</h2><p>Завершите работу в других вкладках и остановите фоновые задания. CMS сделает закрытую копию программы, базы, настроек и фотографий перед заменой файлов.</p>' +
      (canInstall
        ? (s.github
            ? '<p>Сначала скачайте и проверьте подписанный архив. После подтверждения CMS повторно скачает его и сверит контрольную сумму.</p><details><summary>Выбрать ZIP вручную</summary>'
            : '') +
          '<label>Архив Bazaltix CMS<input type="file" id="release-file" accept=".zip,application/zip"></label>' +
          (s.github ? '</details>' : '') +
          '<div class="actions">' +
          button('update-inspect', s.github ? 'Скачать и проверить' : 'Проверить ZIP') +
          button('update-install', 'Установить', 'primary', 'disabled') +
          '</div><p id="release-check" role="status"></p>'
        : '<p class="muted">Установка станет доступна, когда в канале появится совместимая версия и пройдут все проверки.</p>') +
      '<h3>Откат</h3>' +
      (s.rollback
        ? '<p>Вернётся код версии ' +
          esc(s.rollback.from) +
          '. Текущие страницы, фотографии и заявки сохранятся.</p>' +
          (s.rollbackConflicts?.length
            ? '<p class="update-warn">Для отката экспортируйте и удалите несовместимые пакеты · ' +
              esc(s.rollbackConflicts.join(', ')) +
              '</p>'
            : button(
                'update-rollback',
                'Вернуть ' + s.rollback.from,
                '',
                'data-id="' + esc(s.rollback.id) + '"',
              ))
        : '<p>После первого обновления здесь появится предыдущая версия.</p>') +
      '</section></div><section class="panel"><h2>Журнал обновлений</h2>' +
      (s.history
        .map(
          (h) =>
            '<div class="item-row"><strong>' +
            (h.action === 'install' ? 'Установка' : 'Откат') +
            ' · ' +
            esc(h.from) +
            ' → ' +
            esc(h.to) +
            '</strong><small>' +
            esc(new Date(h.at * 1000).toLocaleString('ru')) +
            ' · Снимок ' +
            esc(h.id) +
            '</small></div>',
        )
        .join('') || '<p>Обновлений из админки ещё не было.</p>') +
      '</section>' +
      '<details class="panel packages"><summary>Перенос на другой хостинг</summary><ol><li>Остановите изменения на старом сайте и фоновые задачи. Сделайте закрытую копию по docs/install/BACKUP.md.</li><li>Перенесите код, хранилище storage и public/uploads. Для смены версии используйте инструкцию docs/install/UPDATE.md.</li><li>Укажите public как корень сайта и включите HTTPS. Проверьте раздел «Диагностика».</li><li>Проверьте адрес сайта, вход, фотографии, формы и почту на новом сервере до переключения домена.</li></ol></details>';
    const input = box.querySelector('#release-file');
    if (input)
      input.onchange = () => {
        box.querySelector('[data-action=update-install]').disabled = true;
        box.querySelector('#release-check').textContent = '';
      };
  } catch (e) {
    box.textContent = e.message;
  }
}
registerAction(['update-refresh'], loadUpdates);
registerAction(['update-inspect', 'update-install', 'update-rollback'], async ({ a, id }) => {
  const box = root.querySelector('#release-center'),
    input = box.querySelector('#release-file');
  const file = input?.files[0];
  let data = { id };
  if (a !== 'update-rollback') {
    if (file) {
      data = new FormData();
      data.append('release', file);
    } else if (box.dataset.githubHash) {
      data = { source: 'github', sha256: box.dataset.githubHash };
    } else throw Error('Выберите ZIP релиза.');
  }
  if (a === 'update-inspect') {
    const install = box.querySelector('[data-action=update-install]');
    install.disabled = true;
    const check = box.querySelector('#release-check');
    check.textContent = 'Проверяем содержимое архива…';
    try {
      const result = await api(a, data);
      if (file !== input.files[0]) return;
      check.textContent =
        'Проверена версия ' + result.version + '. Файлов — ' + result.files + '. Контрольная сумма совпала.';
      install.disabled = false;
    } catch (e) {
      check.textContent = e.message;
    }
    return;
  }
  if (
    !confirm(
      a === 'update-install'
        ? 'Создать снимок и установить обновление?'
        : 'Вернуть предыдущую версию программы? Содержимое сайта останется текущим.',
    )
  )
    return;
  const event = await api(a, data);
  box.innerHTML =
    '<section class="panel"><h2>Установлена версия ' +
    esc(event.to) +
    '</h2><p>Откройте панель заново, чтобы загрузить обновлённые файлы.</p><a class="button" href="/admin">Открыть админку</a></section>';
});
