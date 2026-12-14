const apiReadActions = [
  'state',
  'products-list',
  'industry-list',
  'modules-list',
  'users-list',
  'diagnostics',
  'audit',
  'factor-status',
  'readiness',
  'notification-status',
  'notification-settings',
  'session-status',
  'price-audit',
];
const stepLabels = {
 'media-clean':'Удаление выбранных изображений и их копий',
 'redirect-add':'Перенаправление страницы',
 'update-install':'Установка проверенного обновления',
 'update-rollback':'Возврат предыдущей версии программы',
  'extension-change':'Изменение расширений сайта',
  'theme-import':'Импорт темы оформления',
  'industry-add': 'Добавление черновиков отраслевого шаблона',
  'modules-save': 'Изменение профиля и модулей сайта',
  'products-save': 'Изменение витрины товаров',
  'products-export': 'Экспорт каталога товаров',
  'analytics-control': 'Управление статистикой сайта',
  'users-save': 'Изменение доступа сотрудника',
  'seo-save': 'Изменение SEO',
  'trusted-start': 'Начало доверенного редактирования',
  'emergency-lock': 'Аварийная блокировка административного доступа',
  upload: 'Загрузка изображения',
  'notifications-save': 'Изменение получателей и настроек оповещений',
  'notifications-test': 'Постановка тестового оповещения в очередь',
  'notifications-dispatch': 'Ручная доставка оповещений',
  'price-save': 'Сохранение цены',
  'price-delete': 'Удаление цены',
  'page-save': 'Сохранение страницы',
  'page-publish': 'Публикация страницы',
  'global-save': 'Сохранение общего блока',
  'global-publish': 'Публикация общего блока',
  'security-policy': 'Изменение политики безопасности',
  'session-revoke': 'Завершение сессии',
  'session-revoke-all': 'Завершение всех сессий',
  restore: 'Восстановление сайта',
  backup: 'Экспорт резервной копии',
  'backup-check': 'Проверка резервной копии',
  settings: 'Изменение настроек сайта',
  'requests-update': 'Обработка заявки',
  'requests-export': 'Экспорт заявок в CSV',
  'requests-list': 'Просмотр заявок',
  'requests-delete': 'Удаление заявки',
  'requests-purge': 'Очистка заявок',
  'page-delete': 'Удаление страницы',
  'page-purge': 'Окончательное удаление страницы',
  'page-restore': 'Восстановление страницы',
  'page-unpublish': 'Снятие страницы с публикации',
  'category-publish': 'Публикация категории',
  'password-change': 'Смена пароля',
  'kit-install': 'Установка комплекта',
  'category-save': 'Сохранение категории',
  'category-delete': 'Удаление категории',
  'catalog-page': 'Создание страницы справочника',
  'menu-save': 'Сохранение меню',
  'category-menu-save': 'Сохранение дерева меню',
  'redirect-delete': 'Удаление перенаправления',
};
function askStepProof(action, factor) {
  return new Promise((resolve) => {
    const dialog = document.createElement('dialog');
    dialog.className = 'step-proof';
    dialog.innerHTML = `<form method="dialog" autocomplete="off"><h2>Подтверждение операции</h2><p>${esc(stepLabels[action] || action)}</p><label>Текущий пароль<input name="password" type="password" autocomplete="current-password" required maxlength="72"></label>${factor ? '<label>Новый код 2FA или резервный код<input name="code" autocomplete="one-time-code" required maxlength="32"></label><p class="muted">Уже использованный одноразовый код не принимается.</p>' : ''}<div class="step-buttons"><button type="button" class="step-cancel">Отмена</button><button type="submit" class="primary" value="confirm">Подтвердить</button></div></form>`;
    const form = dialog.querySelector('form');
    let proof = null;
    form.addEventListener('submit', () => {
      proof = Object.fromEntries(new FormData(form));
    });
    dialog.querySelector('.step-cancel').addEventListener('click', () => dialog.close('cancel'));
    dialog.addEventListener(
      'close',
      () => {
        const result = dialog.returnValue === 'confirm' ? proof : null;
        form.reset();
        proof = null;
        dialog.remove();
        resolve(result);
      },
      { once: true },
    );
    document.body.append(dialog);
    dialog.showModal();
  });
}
async function api(action, payload = {}, raw = false, automatic = false) {
  const multipart = payload instanceof FormData,
    read = apiReadActions.includes(action),
    body = read ? undefined : multipart ? payload : JSON.stringify(payload);
  const send = (grant) =>
    fetch('/admin?compact=1&api=' + encodeURIComponent(action), {
      ...(automatic && typeof AbortSignal.timeout === 'function'
        ? { signal: AbortSignal.timeout(15000) }
        : {}),
      method: read ? 'GET' : 'POST',
      headers: {
        'X-CSRF-Token': csrf,
        ...(action === 'state' ? { 'X-Bazaltix-State': 'shared-v1' } : {}),
        ...(multipart ? {} : { 'Content-Type': 'application/json' }),
        ...(grant ? { 'X-Step-Up': grant } : {}),
      },
      ...(read ? {} : { body }),
    });
  let r = await send();
  if (!automatic && r.status === 428 && action !== 'step-confirm') {
    const challenge = await r.json();
    const proof = await askStepProof(action, challenge.factor === true);
    if (!proof) throw Error('Операция отменена.');
    let grant;
    try {
      grant = (await api('step-confirm', { action, binding: challenge.binding, ...proof })).grant;
    } finally {
      proof.password = '';
      proof.code = '';
    }
    r = await send(grant);
    grant = '';
  }
  if (!r.ok) {
    let msg = 'Ошибка ' + r.status;
    try {
      msg = (await r.json()).error || msg;
    } catch {}
    throw Object.assign(Error(msg), { status: r.status });
  }
  if (raw) return r;
  const result = await r.json();
  if (action === 'state') {
    for (const row of result.pages) {
      // Draft edits must never mutate the published copy.
      if (row.published === '@draft') row.published = clone(row.draft);
    }
  }
  return result;
}

async function mutate(action, id, data, settingsRev = null) {
  const payload = { id, data };
  if(action==='settings' && settingsRev!==null) payload.siteRev=settingsRev;
  if (['price-save', 'price-delete'].includes(action))
    Object.assign(payload, { partial: true, siteRev: state.rev });
  if (['page-delete', 'page-unpublish'].includes(action)) {
    payload.revision = (record?.id === id ? record : get(state.pages, id))?.revision || '';
  }
  const r = await api(action, payload);
  if (Object.hasOwn(r, 'price')) {
    const i = state.prices.findIndex((p) => p.id === id);
    if (!r.price) {
      if (i >= 0) state.prices.splice(i, 1);
    } else if (i < 0) state.prices.push(r.price);
    else state.prices[i] = r.price;
    state.rev = r.rev;
  } else state = r.state;
  mediaUsageFailed = false;
  releaseReport = null;
  return state;
}

function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  try {
    link.click();
  } finally {
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }
}
function downloadJson(value, filename) {
  downloadBlob(new Blob([JSON.stringify(value, null, 2)], { type: 'application/json' }), filename);
}
