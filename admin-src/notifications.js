async function loadNoticeStatus() {
  const target = root.querySelector('#notification-status');
  if (!target) return;
  try {
    const r = await api('notification-status');
    if (!target.isConnected) return;
    const summary = root.querySelector('#setup-notice-state');
    if (summary)
      summary.textContent = r.error
        ? 'Ошибка конфигурации'
        : r.channels.length
          ? 'Каналы настроены: ' + r.channels.join(', ')
          : 'Каналы отключены';
    target.textContent = r.error
      ? 'Ошибка конфигурации или очереди. Проверьте docs/install/NOTIFICATIONS.md.'
      : `Каналы: ${r.channels.join(', ') || 'выключены'} · В очереди: ${r.pending} · На повторе: ${r.retrying || 0} · Утрачено/просрочено: ${r.dropped}`;
    const log = root.querySelector('#notice-delivery-log');
    if (log) {
      const labels = {
        accepted: 'Принято транспортом',
        'transport-error': 'Ошибка доставки',
        'mail-unavailable': 'PHP mail: почтовая служба отсутствует',
        'mail-error': 'PHP mail: ошибка передачи',
        'smtp-library-missing': 'SMTP: установите или обновите PHPMailer',
        'smtp-dns-or-address': 'SMTP: DNS или недопустимый адрес',
        'smtp-auth': 'SMTP: ошибка авторизации',
        'smtp-tls': 'SMTP: ошибка TLS / сертификата',
        'smtp-connect': 'SMTP: ошибка соединения',
        'smtp-error': 'SMTP: ошибка передачи',
      };
      log.innerHTML =
        '<h3>Последние попытки доставки</h3>' +
        ((r.delivery || [])
          .slice()
          .reverse()
          .map(
            (x) =>
              `<div class="item-row"><div><strong>${esc(labels[x.code] || 'Ошибка доставки')}</strong><small>${esc(new Date(x.at * 1000).toLocaleString())} · ${esc(x.channel)} · ${esc(noticeEventLabels[x.event] || x.event)}</small></div></div>`,
          )
          .join('') || '<p class="muted">Попыток пока нет.</p>');
    }
  } catch (e) {
    if (target.isConnected) target.textContent = e.message;
  }
}

const noticeEventLabels = {
  ...auditLabels,
  'request-new': 'Новая заявка',
  'notifications-change': 'Изменение настроек оповещений',
  'notifications-change-requested': 'Запрос изменения оповещений (старые получатели уведомляются независимо)',
  test: 'Тестовое сообщение',
  'session-revoke': 'Завершение сессии',
  'session-revoke-all': 'Завершение всех сессий',
  'security-policy': 'Политика безопасности',
  'stepup-failed': 'Неудачное подтверждение операции',
  settings: 'Настройки сайта',
};
async function loadNoticeSettings() {
  const target = root.querySelector('#notification-settings');
  if (!target) return;
  try {
    const r = await api('notification-settings');
    if (!target.isConnected) return;
    target.innerHTML = `<form id="notification-settings-form" autocomplete="off" method="post" action="/admin"><h3>Электронная почта</h3><label class="check"><input type="checkbox" name="emailEnabled" ${r.emailEnabled ? 'checked' : ''}> Включить Email</label><label>Адрес получателя<input type="email" name="email" maxlength="254" placeholder="${r.emailSet ? 'Адрес сохранён — оставьте пустым' : 'admin@example.test'}" autocomplete="off"></label><label>Способ отправки<select name="emailTransport"><option value="mail" ${r.emailTransport !== 'smtp' ? 'selected' : ''}>Почтовая служба хостинга (PHP mail)</option><option value="smtp" ${r.emailTransport === 'smtp' ? 'selected' : ''}>SMTP с авторизацией</option></select></label><div id="smtp-fields" ${r.emailTransport === 'smtp' ? '' : 'hidden'}><p class="muted">${r.smtpReady ? 'SMTP-библиотека установлена.' : 'Для SMTP установите PHPMailer 7.5 или новее в ветке 7.x по инструкции docs/install/NOTIFICATIONS.md (composer-smtp.json).'}</p><label>Провайдер (заполнить сервер)<select name="smtpPreset"><option value="">Свой SMTP / выбрать провайдера</option>${(r.smtpProviders || []).map((p, i) => `<option value="${i}" ${p.unsupported ? 'disabled' : ''}>${esc(p.name)}</option>`).join('')}</select></label><label>SMTP-сервер<input name="smtpHost" maxlength="253" value="${esc(r.smtpHost || '')}" placeholder="smtp.example.org"></label><label>Порт и шифрование<select name="smtpPair"><option value="465" ${r.smtpPort !== 587 ? 'selected' : ''}>465 · TLS</option><option value="587" ${r.smtpPort === 587 ? 'selected' : ''}>587 · STARTTLS</option></select></label><label>Логин<input name="smtpUser" maxlength="254" autocomplete="off" placeholder="${r.smtpUserSet ? 'Логин сохранён — оставьте пустым' : 'Полный адрес почты'}"></label><label>Пароль приложения<input name="smtpPassword" type="password" maxlength="256" autocomplete="new-password" placeholder="${r.smtpPasswordSet ? 'Пароль сохранён — оставьте пустым' : 'Введите пароль приложения'}"></label><label>Адрес отправителя<input name="smtpFrom" type="email" maxlength="254" autocomplete="off" placeholder="${r.smtpFromSet ? 'Адрес сохранён — оставьте пустым' : 'Обычно адрес SMTP-аккаунта'}"></label></div><details><summary>Справка по почтовым провайдерам</summary>${(r.smtpProviders || []).map((p) => `<div class="item-row"><div><strong>${esc(p.name)}</strong><small>${esc(p.host)} · ${p.port} · ${p.security === 'smtps' ? 'TLS' : 'STARTTLS'}</small><p>${esc(p.help)}</p><a href="${esc(p.url)}" target="_blank" rel="noopener noreferrer">Официальная справка</a></div></div>`).join('')}<p class="muted">Не используйте основной пароль почты, если доступен пароль приложения. Адрес получателя может отличаться от адреса отправителя. OAuth2 не поддерживается.</p></details><h3>Telegram</h3><label class="check"><input type="checkbox" name="telegramEnabled" ${r.telegramEnabled ? 'checked' : ''}> Включить Telegram</label><label>Bot Token<input type="password" name="token" maxlength="128" autocomplete="new-password" placeholder="${r.tokenSet ? 'Токен сохранён — оставьте пустым' : 'Введите токен бота'}"></label><label>Chat ID<input name="chat" maxlength="21" autocomplete="off" placeholder="${r.chatSet ? 'Chat ID сохранён — оставьте пустым' : 'Введите Chat ID'}"></label><p class="muted">Пустые поля сохраняют прежние значения. Сохранённые реквизиты не выдаются в браузер.</p><h3>События</h3>${r.available.map((e) => `<label class="check"><input type="checkbox" name="events" value="${esc(e)}" ${r.events.includes(e) ? 'checked' : ''}> ${esc(noticeEventLabels[e] || e)}</label>`).join('')}<input type="hidden" name="revision" value="${esc(r.revision)}"><button type="submit" class="primary">Сохранить оповещения</button></form><p class="muted">Тест ставит сообщение в очередь. Ручная доставка обрабатывает не более одного сообщения на канал; подтверждение доставки смотрите в почте или чате.</p>${button('notice-test', 'Поставить тест в очередь')}${button('notice-dispatch', 'Обработать очередь вручную')}<div id="notice-delivery-log"></div>`;
    const f = target.querySelector('form');
    f.elements.emailTransport.addEventListener('change', () => {
      f.querySelector('#smtp-fields').hidden = f.elements.emailTransport.value !== 'smtp';
    });
    f.elements.smtpPreset.addEventListener('change', () => {
      if (f.elements.smtpPreset.value === '') return;
      const p = r.smtpProviders[Number(f.elements.smtpPreset.value)];
      if (p && !p.unsupported) {
        f.elements.smtpHost.value = p.host;
        f.elements.smtpPair.value = String(p.port);
        f.elements.smtpPassword.value = '';
      }
    });
    await loadNoticeStatus();
  } catch (e) {
    if (target.isConnected) target.textContent = e.message;
  }
}
root.addEventListener('submit', async (ev) => {
  if (ev.target.id !== 'notification-settings-form') return;
  ev.preventDefault();
  if (busy) return;
  busy = true;
  flash('Сохраняем настройки…');
  const passwordButton = root.querySelector('#password-change-form button[type=submit]');
  if (passwordButton) passwordButton.disabled = true;
  ev.target.querySelector('button[type=submit]').disabled = true;
  const f = ev.target,
    v = new FormData(f),
    payload = {
      emailEnabled: f.elements.emailEnabled.checked,
      telegramEnabled: f.elements.telegramEnabled.checked,
      email: v.get('email').trim(),
      emailTransport: v.get('emailTransport'),
      smtpHost: v.get('smtpHost').trim(),
      smtpPort: Number(v.get('smtpPair')),
      smtpSecurity: v.get('smtpPair') === '587' ? 'starttls' : 'smtps',
      smtpUser: v.get('smtpUser').trim(),
      smtpPassword: v.get('smtpPassword'),
      smtpFrom: v.get('smtpFrom').trim(),
      token: v.get('token').trim(),
      chat: v.get('chat').trim(),
      events: v.getAll('events'),
      revision: v.get('revision'),
    };
  try {
    await api('notifications-save', payload);
    await loadNoticeSettings();
    await loadNoticeStatus();
    await loadAudit();
    flash('Настройки оповещений сохранены.');
  } catch (e) {
    flash('', e.message);
  } finally {
    payload.token = '';
    payload.smtpPassword = '';
    f.elements.token.value = '';
    f.elements.smtpPassword.value = '';
    if (passwordButton) passwordButton.disabled = false;
    f.querySelector('button[type=submit]').disabled = false;
    busy = false;
  }
});
