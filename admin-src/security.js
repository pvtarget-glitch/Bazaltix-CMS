const auditLabels = {
  'industry-add': 'Добавление черновиков отраслевого шаблона',
  'modules-save': 'Изменение профиля и модулей сайта',
  'products-save': 'Изменение витрины товаров',
  'products-export': 'Экспорт каталога товаров',
  'analytics-enable': 'Включение аналитики',
  'analytics-disable': 'Отключение аналитики',
  'analytics-clear': 'Очистка аналитики',
  'requests-update': 'Обработка заявки',
  'requests-export': 'Экспорт заявок',
  'request-delete': 'Удаление заявки',
  'requests-purge': 'Очистка заявок',
  'users-save': 'Изменение доступа',
  'seo-save': 'SEO страницы',
  'trusted-start': 'Начало доверенного редактирования',
  'trusted-stop': 'Завершение доверенного редактирования',
  'emergency-lock': 'Аварийная блокировка',
  'emergency-unlock': 'Снятие аварийной блокировки',
  'integrity-failed': 'Нарушение целостности файлов',
  'notifications-change': 'Изменение оповещений',
  'price-change': 'Изменение цен / прайс-блоков',
  'page-restore': 'Восстановление страницы из корзины',
  'page-purge': 'Окончательное удаление страницы',
  install: 'Первичная установка',
  login: 'Вход',
  logout: 'Выход',
  'login-failed': 'Неудачный вход',
  'password-change': 'Смена пароля',
  'password-change-failed': 'Неверный текущий пароль',
  'password-recovery': 'Восстановление пароля через консоль',
  'factor-enable': 'Включение 2FA',
  'factor-disable': 'Отключение 2FA',
  'factor-recovery': 'Аварийный сброс 2FA',
  'factor-login-failed': 'Неверный или использованный код 2FA',
  'page-save': 'Сохранение черновика',
  'page-publish': 'Публикация страницы',
  'page-unpublish': 'Снятие с публикации',
  'page-delete': 'Удаление страницы',
  'category-save': 'Настройки категории',
  'category-publish': 'Массовая публикация',
  'category-seo': 'Массовое SEO',
  'kit-install': 'Установка комплекта',
  'global-save': 'Черновик общего блока',
  'global-publish': 'Публикация общего блока',
  'menu-save': 'Изменение меню',
  'category-menu-save': 'Изменение дерева меню',
  'category-menu-sync': 'Синхронизация меню',
  'category-menu-generate': 'Создание дерева меню',
  settings: 'Настройки сайта',
  upload: 'Загрузка изображения',
  backup: 'Экспорт резервной копии',
  restore: 'Восстановление резервной копии',
};
function personalSecurity() {
  return `<div class="panel security-panel"><h2>Смена пароля</h2><p>После смены пароля все ваши сессии, включая текущую, завершатся. Потребуется войти заново.</p><form id="password-change-form" method="post" action="/admin" autocomplete="on"><label>Текущий пароль<input name="current" type="password" autocomplete="current-password" required></label><label>Новый пароль<input name="new" type="password" autocomplete="new-password" required minlength="12"></label><label>Повторите новый пароль<input name="confirm" type="password" autocomplete="new-password" required minlength="12"></label><label class="check"><input type="checkbox" id="show-passwords"> Показать пароли</label><p class="muted">От 12 до 72 байт UTF-8. Используйте длинный уникальный пароль.</p><button class="primary" type="submit">Изменить пароль</button></form></div><div class="panel security-panel"><h2>Двухфакторная авторизация</h2><div id="factor-panel">Загрузка…</div></div><div class="panel security-panel"><h2>Активные сессии и защита операций</h2><p>Сеансы завершаются на сервере. Повторное подтверждение требует пароль и новый код 2FA, если она включена.</p><div id="session-control">Загрузка…</div>`;
}
function securityView() {
  if (!isOwner())
    return (
      pageHeader('Безопасность', state.account.login) +
      personalSecurity() +
      '</div>' +
      (can('audit')
        ? '<section class="panel"><h2>Журнал действий</h2><div id="audit-list"></div></section>'
        : '')
    );
  return (
    pageHeader('Безопасность', 'Управление паролем администратора и журнал действий.') +
    `<section class="panel" id="security-setup-steps"><h2>Быстрая настройка безопасности</h2><p class="muted">Необязательный помощник. Настройки можно менять позднее; работа сайта не блокируется.</p><div class="item-row"><div><strong>1. Профиль и сроки сессий</strong><small id="setup-profile-state">Загрузка…</small></div>${button('security-jump', 'Настроить', '', 'data-target="session-control"')}</div><div class="item-row"><div><strong>2. Двухфакторная авторизация</strong><small id="setup-factor-state">Загрузка…</small></div>${button('security-jump', 'Настроить', '', 'data-target="factor-panel"')}</div><div class="item-row"><div><strong>3. Оповещения</strong><small id="setup-notice-state">Загрузка…</small></div>${button('security-jump', 'Настроить', '', 'data-target="notification-settings"')}</div></section>${personalSecurity()}<h3>Аварийная блокировка</h3><p class="muted">Завершит все сессии и запретит вход в админку. Публичный сайт и приём заявок продолжат работу. Снятие — только владельцем хостинга (tools/admin-lock.php unlock). Не включайте, если у вас нет доступа к серверу.</p>${button('emergency-lock', 'Заблокировать админку', 'danger')}</div><div class="panel"><h2>Журнал изменения цен</h2><p class="muted">Последние 100 событий, до 20 объектов за событие; для блоков — краткие фрагменты. Это локальный журнал, не независимое хранилище.</p>${button('price-audit-refresh', 'Обновить журнал цен')}<div id="price-audit-list">Загрузка…</div></div><div class="panel"><h2>Оповещения</h2><p>Настройте каналы и события здесь. Изменения требуют пароля и свежего кода 2FA, если она включена. Старые получатели получают отдельное оповещение. Для фоновой доставки нужен планировщик. Данные заявок не пересылаются.</p><div id="notification-status">Загрузка…</div><div id="notification-settings">Загрузка настроек…</div></div><div class="panel"><h2>Журнал действий</h2><p class="muted">Последние 200 событий. Пароли, токены, содержимое запросов и IP-адреса здесь не сохраняются.</p>${button('audit-refresh', 'Обновить журнал')}<div id="audit-list" aria-live="polite">Загрузка…</div></div><div class="panel"><h2>Если пароль забыт</h2><p>Владелец доступа к серверу может выполнить <code>php password.php</code> из папки CMS. Публичного сброса пароля нет.</p></div>`
  );
}
async function loadAudit() {
  const target = document.querySelector('#audit-list');
  if (!target) return;
  try {
    const r = await api('audit');
    if (!target.isConnected) return;
    target.innerHTML =
      r.events
        .map(
          (e) =>
            `<div class="item-row"><strong>${esc(auditLabels[e.event] || e.event)} · ${esc(e.user || '—')} ${e.target ? '→ ' + esc(e.target) : ''}</strong><small>${esc(new Date(e.at).toLocaleString('ru-RU'))}</small></div>`,
        )
        .join('') || '<p>Журнал пуст.</p>';
  } catch (e) {
    if (target.isConnected) target.textContent = e.message;
  }
}
root.addEventListener('change', (ev) => {
  if (ev.target.id === 'show-passwords')
    for (const el of root.querySelectorAll('#password-change-form input[name]'))
      el.type = ev.target.checked ? 'text' : 'password';
});
root.addEventListener('submit', async (ev) => {
  if (ev.target.id !== 'password-change-form') return;
  ev.preventDefault();
  if (busy) return;
  const form = ev.target,
    values = new FormData(form);
  const data = Object.fromEntries(values.entries());
  if (data.new !== data.confirm) {
    flash('', 'Новые пароли не совпадают.');
    return;
  }
  if (!confirm('Сменить пароль и завершить все ваши сессии?')) return;
  busy = true;
  const submit = form.querySelector('button[type=submit]');
  submit.disabled = true;
  try {
    await api('password-change', data);
    form.reset();
    alert('Пароль изменён. Войдите с новым паролем.');
    location.replace('/admin');
  } catch (e) {
    form.reset();
    for (const el of form.querySelectorAll('input[name]')) el.type = 'password';
    flash('', e.message);
  } finally {
    busy = false;
    submit.disabled = false;
  }
});

async function loadFactor() {
  const target = document.querySelector('#factor-panel');
  if (!target) return;
  try {
    const info = await api('factor-status');
    if (!target.isConnected) return;
    target.innerHTML = info.enabled
      ? `<p>Включена. Осталось резервных кодов: ${Number(info.remaining)}.</p><form id="factor-form" method="post" action="/admin" data-action="factor-disable"><label>Текущий пароль<input name="password" type="password" autocomplete="current-password" required></label><label>Код приложения или резервный код<input name="code" autocomplete="one-time-code" required maxlength="32"></label><button type="submit" class="danger">Отключить 2FA</button></form><p class="muted">При потере доступа к приложению и резервным кодам владелец сервера может выполнить <code>php password.php --reset-2fa</code>.</p>`
      : `<p>Отключена. Для входа можно дополнительно требовать код приложения-аутентификатора.</p><form id="factor-form" method="post" action="/admin" data-action="factor-start"><label>Текущий пароль<input name="password" type="password" autocomplete="current-password" required></label><button class="primary" type="submit">Начать настройку</button></form>`;
  } catch (e) {
    if (target.isConnected) target.textContent = e.message;
  }
}
root.addEventListener('submit', async (ev) => {
  if (ev.target.id !== 'factor-form') return;
  ev.preventDefault();
  if (busy) return;
  const form = ev.target,
    action = form.dataset.action,
    data = Object.fromEntries(new FormData(form)),
    target = document.querySelector('#factor-panel');
  if (action === 'factor-disable' && !confirm('Отключить 2FA и завершить все ваши сессии?')) return;
  busy = true;
  const submit = form.querySelector('button');
  submit.disabled = true;
  try {
    const r = await api(action, data);
    form.reset();
    if (action === 'factor-start') {
      target.innerHTML = `<p>Добавьте аккаунт Bazaltix CMS вручную в приложение-аутентификатор (TOTP, SHA-1, 6 цифр, 30 секунд). Настройка действует 10 минут.</p><label>Секретный ключ<input readonly value="${esc(r.secret)}" autocomplete="off"></label><form id="factor-form" method="post" action="/admin" data-action="factor-enable"><label>Текущий пароль<input name="password" type="password" autocomplete="current-password" required></label><label>Код приложения<input name="code" inputmode="numeric" autocomplete="one-time-code" required pattern="[0-9]{6}"></label><button class="primary" type="submit">Включить 2FA</button></form>`;
    } else if (action === 'factor-enable') {
      root.innerHTML = `<main class="login recovery-screen"><h1>Сохраните резервные коды</h1><p>Двухфакторная авторизация включена. Все ваши сессии завершены. Каждый код можно использовать один раз. Коды больше не будут показаны.</p><pre>${esc(r.codes.join('\n'))}</pre><p>Сохраните их в надёжном месте. Для входа с кодом приложения дождитесь следующего кода, если текущий уже использовали при настройке.</p><a href="/admin">Перейти ко входу</a></main>`;
    } else {
      location.replace('/admin');
    }
  } catch (e) {
    form.reset();
    flash('', e.message);
  } finally {
    busy = false;
    submit.disabled = false;
  }
});

const policyFlags107 = [
  'protectPrices',
  'protectPublish',
  'protectEditing',
  'protectSensitive',
  'protectRequests',
];
const profilePresets107 = {
  basic: [false, false, false, false, false],
  balanced: [true, true, false, false, true],
  strict: [true, true, true, true, true],
};
const policyLabels107 = {
  protectPrices: 'Изменение общего прайса и установка комплектов',
  protectPublish: 'Публикация страниц и общих блоков (включая локальные цены), снятие и удаление страниц',
  protectEditing: 'Черновики, дизайн, меню, медиа, категории и другие операции редактирования',
  protectSensitive: 'Удаление в корзину, экспорт ZIP и дополнительные настройки',
  protectRequests: 'Просмотр и удаление отдельных заявок',
};
function applySecuritySummary(r) {
  securitySummary = r;
  trustClockOffset = Number(r.serverNow || Math.floor(Date.now() / 1000)) - Math.floor(Date.now() / 1000);
  renderSecuritySummary();
}
async function refreshSecuritySummary() {
  try {
    applySecuritySummary(await api('session-status'));
  } catch {
    securitySummary = null;
    renderSecuritySummary();
  }
}
function trustRemaining() {
  return Math.max(
    0,
    Number(securitySummary?.trustedUntil || 0) - Math.floor(Date.now() / 1000) - trustClockOffset,
  );
}
function renderSecuritySummary() {
  const t = root.querySelector('#trusted-status'),
    w = root.querySelector('#security-welcome'),
    r = securitySummary,
    n = trustRemaining();
  if (t) {
    t.hidden = !n;
    if (n) t.textContent = `Доверенный режим: ${Math.floor(n / 60)}:${String(n % 60).padStart(2, '0')}`;
  }
  const sp = root.querySelector('#setup-profile-state'),
    sf = root.querySelector('#setup-factor-state');
  if (sp && r)
    sp.textContent = r.needsSetup
      ? 'Действует сбалансированный профиль по умолчанию'
      : {
          basic: 'Базовый',
          balanced: 'Сбалансированный',
          strict: 'Максимальный',
          custom: 'Пользовательский',
        }[r.policy.profile] || 'Прежняя политика';
  if (sf && r) sf.textContent = r.factor ? 'Включена' : 'Не настроена — рекомендуется';
  const c = root.querySelector('#trusted-countdown');
  if (c)
    c.textContent = n ? `Осталось ${Math.floor(n / 60)}:${String(n % 60).padStart(2, '0')}` : 'Не активен';
  if (w) {
    const show = isOwner() && !!r?.needsSetup && view === 'pages';
    w.hidden = !show;
    if (show && !w.innerHTML)
      w.innerHTML = `<div class="panel"><h2>Безопасность сайта</h2><p>Проверьте профиль защиты, двухфакторную авторизацию и оповещения.</p>${button('nav', 'Настроить безопасность', 'primary', 'data-view="security"')}</div>`;
  }
}
setInterval(renderSecuritySummary, 1000);
async function loadSessionControl() {
  const target = root.querySelector('#session-control');
  if (!target) return;
  try {
    const r = await api('session-status');
    if (!target.isConnected) return;
    applySecuritySummary(r);
    if (!isOwner()) {
      target.innerHTML = r.sessions
        .map(
          (s) =>
            `<div class="item-row">${s.current ? 'Текущая сессия' : 'Сессия'} · ${esc(new Date(s.lastSeen * 1000).toLocaleString('ru-RU'))}${button('session-revoke', 'Завершить', '', 'data-id="' + esc(s.id) + '"')}</div>`,
        )
        .join('');
      return;
    }
    const p = r.policy;
    const profile = p.profile || 'legacy';
    const opts = (values, selected, suffix) =>
      values
        .map((v) => `<option value="${v}" ${v === selected ? 'selected' : ''}>${v} ${suffix}</option>`)
        .join('');
    target.innerHTML = `<form id="session-policy-form"><h3>Профиль безопасности</h3>${r.needsSetup ? '<p class="muted">Шаг 1: выберите профиль. Затем настройте 2FA и оповещения в разделе «Безопасность». Мастер необязателен.</p>' : ''}<label>Профиль<select name="profile">${[['basic', 'Базовый — первоначальная настройка'], ['balanced', 'Сбалансированный — рекомендуется'], ['strict', 'Максимальный'], ['custom', 'Пользовательский'], ...(profile === 'legacy' ? [['legacy', 'Прежняя политика (1.0.5/1.0.6)']] : [])].map(([v, t]) => `<option value="${v}" ${v === profile ? 'selected' : ''}>${t}</option>`).join('')}</select></label><p class="muted" id="profile-explanation"></p><label>Бездействие, минут<select name="idle">${opts([5, 10, 15, 30, 60], p.idle, 'мин')}</select></label><label>Абсолютный срок, часов<select name="absolute">${opts([1, 2, 4, 8, 12], p.absolute, 'ч')}</select></label>${policyFlags107.map((k) => `<label class="check"><input name="${k}" type="checkbox" ${p[k] ? 'checked' : ''}> ${policyLabels107[k]}</label>`).join('')}<p class="muted">Для новых профилей смена защищённых контактов, правовых настроек, параметров безопасности и оповещений, восстановление архива, необратимое удаление и смена пароля всегда требуют отдельного подтверждения. Смена профиля завершает доверенные окна всех сессий.</p><button class="primary" type="submit">Сохранить политику безопасности</button></form><h3>Доверенное редактирование</h3><p id="trusted-countdown" role="status">Не активен</p><p class="muted">Однократная проверка пароля и 2FA открывает ограниченное окно для разрешённых действий с содержимым. Оно не продлевается автоматически. Критические действия и защищённый профилем доступ к заявкам подтверждаются отдельно. Похищенная сессия может использовать активное окно.</p>${profile === 'legacy' ? '<p>Для доверенного режима выберите и сохраните один из новых профилей.</p>' : `<label>Продолжительность<select id="trusted-minutes">${opts([5, 15, 30], 15, 'мин')}</select></label><div class="actions">${button('trusted-start', 'Начать доверенное редактирование', 'primary')}${button('trusted-stop', 'Завершить доверенный режим')}</div>`}<h3>Подключения (${r.sessions.length})</h3>${button('session-refresh', 'Обновить')}${button('session-revoke-all', 'Завершить все сессии', 'danger')}<div>${r.sessions.map((x) => `<div class="item-row session-row"><div><strong>${x.current ? 'Текущая сессия' : 'Другая сессия'} · ${esc(x.id.slice(0, 12))}</strong><p class="muted">Вход: ${esc(new Date(x.started * 1000).toLocaleString('ru-RU'))}<br>Активность: ${esc(new Date(x.lastSeen * 1000).toLocaleString('ru-RU'))}<br>Истекает не позднее: ${esc(new Date(x.expires * 1000).toLocaleString('ru-RU'))}</p></div><button data-action="session-revoke" data-id="${esc(x.id)}">Завершить</button></div>`).join('')}</div>`;
    const f = target.querySelector('#session-policy-form');
    const update = () => {
      const v = f.elements.profile.value;
      const preset = profilePresets107[v];
      if (preset) policyFlags107.forEach((k, i) => (f.elements[k].checked = preset[i]));
      for (const k of policyFlags107)
        f.elements[k].disabled =
          v !== 'custom' && !(v === 'legacy' && ['protectPrices', 'protectSensitive'].includes(k));
      f.querySelector('#profile-explanation').textContent = {
        basic: 'Обычное редактирование без дополнительных запросов; критические действия защищены.',
        balanced: 'Черновики свободны; публикация, цены и заявки требуют подтверждения.',
        strict: 'Все группы защищены; для редактирования можно открыть доверенное окно.',
        custom: 'Выберите группы, которые необходимо подтверждать.',
        legacy: 'Сохранена прежняя политика. Для новых гарантий выберите новый профиль.',
      }[v];
    };
    f.elements.profile.addEventListener('change', update);
    update();
    renderSecuritySummary();
  } catch (e) {
    if (target.isConnected) target.textContent = e.message;
  }
}
root.addEventListener('submit', async (ev) => {
  if (ev.target.id !== 'session-policy-form') return;
  ev.preventDefault();
  if (busy) return;
  busy = true;
  const f = ev.target;
  const p = { idle: Number(f.elements.idle.value), absolute: Number(f.elements.absolute.value) };
  if (f.elements.profile.value === 'legacy') {
    p.protectPrices = f.elements.protectPrices.checked;
    p.protectSensitive = f.elements.protectSensitive.checked;
  } else {
    p.profile = f.elements.profile.value;
    for (const k of policyFlags107) p[k] = f.elements[k].checked;
  }
  try {
    const r = await api('security-policy', p);
    if (r.logout) {
      location.href = '/admin';
      return;
    }
    await loadSessionControl();
    await loadAudit();
    flash('Политика безопасности сохранена.');
  } catch (e) {
    flash('', e.message);
  } finally {
    busy = false;
  }
});
async function loadPriceAudit() {
  const target = root.querySelector('#price-audit-list');
  if (target && !moduleEnabled('prices')) {target.closest('.panel').hidden=true;return;}
  if (!target) return;
  try {
    const r = await api('price-audit');
    if (!target.isConnected) return;
    target.innerHTML =
      r.events
        .map(
          (e) =>
            `<details class="price-audit-entry"><summary>${esc(new Date(e.at).toLocaleString('ru-RU'))} · ${esc(stepLabels[e.action] || e.action)} · объектов: ${Number(e.count)}</summary><p class="muted">Сессия: ${esc(e.session || '—')}</p>${e.changes.map((c) => `<div class="price-audit-change"><small>${esc(c.object)}</small><p>Было: ${esc(c.before ?? '—')}</p><p>Стало: ${esc(c.after ?? '—')}</p></div>`).join('')}${e.count > e.changes.length ? '<p class="muted">Остальные изменения не показаны (лимит журнала).</p>' : ''}</details>`,
        )
        .join('') || '<p>Изменений цен пока нет.</p>';
  } catch (e) {
    if (target.isConnected) target.textContent = e.message;
  }
}
