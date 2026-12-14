registerAction(['nav'], async ({ el }) => {
  go(el.dataset.view);
});
registerAction(['audit-refresh'], async () => {
  await loadAudit();
});
registerAction(['price-audit-refresh'], async () => {
  await loadPriceAudit();
});
registerAction(['session-refresh'], async () => {
  await loadSessionControl();
});
registerAction(['security-jump'], async ({ el }) => {
  const target = root.querySelector('#' + el.dataset.target);
  target?.closest('.panel')?.scrollIntoView({ block: 'start' });
});
registerAction(['trusted-start'], async () => {
  const minutes = Number(root.querySelector('#trusted-minutes')?.value || 15);
  await api('trusted-start', { minutes });
  await loadSessionControl();
  await loadAudit();
  flash('Доверенное редактирование включено.');
});
registerAction(['trusted-stop'], async () => {
  await api('trusted-stop', {});
  await refreshSecuritySummary();
  if (view === 'security') await loadSessionControl();
  flash('Доверенное редактирование завершено.');
});
registerAction(['emergency-lock'], async () => {
  if (confirm('Заблокировать административный доступ для всех? Для снятия нужен доступ владельца сервера.')) {
    await api('emergency-lock', {});
    location.href = '/admin';
  }
});
registerAction(['notice-test'], async () => {
  await api('notifications-test', {});
  await loadNoticeStatus();
  flash('Тестовое сообщение поставлено в очередь.');
});
registerAction(['notice-dispatch'], async () => {
  const r = await api('notifications-dispatch', {});
  await loadNoticeStatus();
  flash(
    r.busy
      ? 'Обработчик уже запущен.'
      : `Передано службе доставки: ${r.sent}; ошибок: ${r.failed}. Проверьте получателя.`,
  );
});
registerAction(['session-revoke', 'session-revoke-all'], async ({ a, id }) => {
  if (
    !confirm(
      a === 'session-revoke-all' ? 'Завершить все сеансы, включая текущий?' : 'Завершить выбранный сеанс?',
    )
  )
    return;
  const r = await api(a, { id });
  if (view === 'users') return loadTeam();
  if (r.logout) {
    location.href = '/admin';
    return;
  }
  await loadSessionControl();
  await loadAudit();
});
