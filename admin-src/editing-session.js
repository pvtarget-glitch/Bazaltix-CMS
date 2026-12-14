let editing = null;
function beginEditing() {
  const initial = JSON.stringify(editor);
  editing = {
    slot: recoveryPrefix + uid(),
    serial: 0,
    local: false,
    warning: '',
    message: '',
    savedAt: null,
    checkpoints: [],
    undo: [],
    redo: [],
    last: initial,
    base: initial,
    group: null,
    when: 0,
    position: 0,
    paused: false,
    pending: null,
    retries: 0,
  };
  if (dirty) trackEdit();
}
function endEditing() {
  canvasWide = false;
  if (!editing) return;
  clearTimeout(editing.timer);
  clearTimeout(previewTimer);
  clearRecovery(editing);
  editing = null;
}
function saveBar() {
  return `<div class="save-bar">
 <div class="actions">${button('edit-undo', '↶ Отменить', '', 'title="Ctrl+Z"')}${button('edit-redo', '↷ Повторить', '', 'title="Ctrl+Y или Ctrl+Shift+Z"')}<button type="button" data-build="points">Снимки</button></div>
 <div role="status" aria-live="polite" id="save-status"></div></div>`;
}
function updateSaveBar() {
  const el = root.querySelector('#save-status');
  if (!el || !editing || view !== 'editor') return;
  const s = editing;
  const status = [];
  if (!navigator.onLine) status.push('Нет связи с сетью');
  if (s.pending) status.push('Сохранение…');
  else if (s.message) status.push(s.message);
  else if (dirty && tab === 'history' && record)
    status.push('Автосохранение продолжится после выхода из истории');
  else if (dirty)
    status.push(record ? 'Есть изменения' : 'Новая страница · сохраните первый черновик вручную');
  else status.push(s.savedAt ? 'Сохранено' : 'Без изменений');
  if (s.local && dirty) status.push('Копия в браузере');
  if (s.savedAt) status.push('На сервере в ' + s.savedAt);
  if (s.warning) status.push(s.warning);
  el.textContent = status.join(' · ');
  el.dataset.tone =
    s.warning || s.paused || !navigator.onLine || s.retries ? 'warn' : dirty ? 'pending' : 'ok';
  for (const key of ['undo', 'redo']) {
    const b = root.querySelector('[data-action="edit-' + key + '"]');
    if (b) b.disabled = !s[key].length || !!s.pending;
  }
}
function pushSnapshot(list, text, index) {
  list.push({ text, index });
  let length = 0;
  for (let i = list.length - 1; i >= 0; i--) {
    length += list[i].text.length;
    if (list.length - i > 50 || length > 4000000) {
      list.splice(0, i + 1);
      break;
    }
  }
}
function trackEdit(group = null) {
  const s = editing;
  if (!s || view !== 'editor') return;
  const text = JSON.stringify(editor);
  if (text !== s.last) {
    if (!group || group !== s.group || Date.now() - s.when > 750) pushSnapshot(s.undo, s.last, s.position);
    s.redo = [];
    s.last = text;
    s.position = active;
    s.group = group;
    s.when = Date.now();
  }
  if (!s.paused) s.message = '';
  cacheRecovery(s);
  scheduleDraft();
  updateSaveBar();
}
function historyStep(redo, fromButton = false) {
  const s = editing;
  if (!s || (busy && !fromButton) || s.pending || view !== 'editor') return;
  const target = (redo ? s.redo : s.undo).pop();
  if (!target) return;
  pushSnapshot(redo ? s.undo : s.redo, JSON.stringify(editor), active);
  s.group = null;
  editor = JSON.parse(target.text);
  if (record) editor.id = record.id;
  s.last = JSON.stringify(editor);
  active = s.position = Math.max(0, Math.min(target.index, editor.blocks.length - 1));
  dirty = s.last !== s.base;
  if (!dirty) {
    s.retries = 0;
    clearRecovery(s);
    clearTimeout(s.timer);
    s.message = '';
  } else trackEdit();
  render();
}
function editShortcut(event) {
  if (
    view !== 'editor' ||
    event.isComposing ||
    event.altKey ||
    !(event.ctrlKey || event.metaKey) ||
    document.querySelector('dialog[open]')
  )
    return;
  const z = event.code === 'KeyZ' || event.key.toLowerCase() === 'z';
  const y = event.code === 'KeyY' || event.key.toLowerCase() === 'y';
  if (!z && !y) return;
  if (event.target.matches?.('input[type=search]')) return;
  event.preventDefault();
  historyStep(y || event.shiftKey);
}
document.addEventListener('keydown', editShortcut);
registerAction(['edit-undo', 'edit-redo'], ({ a }) => historyStep(a === 'edit-redo', true));
function scheduleDraft(delay = 6000) {
  const s = editing;
  if (!s) return;
  clearTimeout(s.timer);
  if (!record || !dirty || s.paused || !navigator.onLine) return;
  s.timer = setTimeout(async () => {
    if (s !== editing || !dirty || view !== 'editor' || !navigator.onLine || s.paused) return;
    if (busy || s.pending || tab === 'history' || document.querySelector('dialog[open]')) {
      scheduleDraft(1500);
      return;
    }
    if (!editor.title.trim()) {
      s.message = 'Заполните название для автосохранения';
      updateSaveBar();
      return;
    }
    try {
      await savePage(false, true);
    } catch {
      /* The status bar reports failure. */
    }
  }, delay);
}
function reportWriteError(err) {
  const s = editing;
  if (!s) return;
  if (err.status === 409) {
    s.paused = true;
    s.message = 'Версия изменилась. Сохраните вручную для сравнения.';
  } else if ([428, 401, 403].includes(err.status)) {
    s.paused = true;
    s.message = 'Автосохранение приостановлено. Требуется подтверждение или вход.';
  } else if (err.status === 400) {
    s.message = err.message;
  } else if (!err.status && !(err instanceof TypeError) && err.name !== 'TimeoutError') {
    s.message = err.message;
    s.paused = true;
  } else {
    s.message =
      record && !s.paused
        ? 'Сервер недоступен. Повторим сохранение черновика.'
        : 'Сервер недоступен. Повторите сохранение вручную.';
    scheduleDraft(Math.min(60000, 5000 * 2 ** Math.min(4, s.retries++)));
  }
  updateSaveBar();
}
async function savePage(publish, automatic = false) {
  const s = editing;
  if (!s) return;
  if (s.pending) {
    if (automatic) return;
    await s.pending;
    if (s !== editing || s.paused) return;
  }
  clearTimeout(s.timer);
  s.group = null;
  s.message = '';
  s.pending = writePage(publish, automatic);
  updateSaveBar();
  try {
    await s.pending;
  } catch (err) {
    reportWriteError(err);
    throw err;
  } finally {
    s.pending = null;
    updateSaveBar();
  }
}
window.addEventListener('offline', () => {
  updateSaveBar();
});
window.addEventListener('online', () => {
  updateSaveBar();
  scheduleDraft(1000);
});
