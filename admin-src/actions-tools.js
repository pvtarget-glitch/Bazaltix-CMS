registerAction(['clipboard-copy'], async () => {
  blockClipboard = clone(editor.blocks[active]);
  notice = 'Блок скопирован. Откройте другую страницу и нажмите «Вставить скопированный блок».';
  render();
});
registerAction(['clipboard-paste'], async () => {
  if (blockClipboard) {
    const b = clone(blockClipboard);
    b.id = uid();
    editor.blocks.splice(Math.min(active + 1, editor.blocks.length), 0, b);
    active = editor.blocks.indexOf(b);
    touch();
    render();
  }
});
registerAction(['readiness-refresh'], async () => {
  await loadReadiness();
});
registerAction(['readiness-filter'], async () => {
  readinessOnlyIssues = !readinessOnlyIssues;
  render();
});
registerAction(['diagnostics-refresh'], async () => {
  await refreshDiagnostics();
});
registerAction(['cache-control'], async ({ el }) => {
  const result = await api('cache-control', { operation: el.dataset.operation });
  diagnostics.performance = result.performance;
  render();
  flash('Кеш обновлён. Статистика сброшена.');
});
