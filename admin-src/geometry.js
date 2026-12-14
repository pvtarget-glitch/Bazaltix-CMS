// Map drag gestures to the same validated properties used in the block settings.
const lookParts = {
  color: ['Цвета', ['bg', 'fill', 'titleColor', 'textColor']],
  text: ['Типографика', ['titleSize', 'textSize', 'textAlign', 'phoneTitle', 'phoneAlign']],
  size: [
    'Размеры и отступы',
    [
      'sectionWidth',
      'phoneWidth',
      'maxBody',
      'minHeight',
      'phoneHeight',
      'spacing',
      'padTop',
      'padBottom',
      'phonePad',
      'tileGap',
    ],
  ],
};
function copyPart(block, keys) {
  if (!copiedLook) return;
  for (const key of keys) {
    if (Object.hasOwn(copiedLook, key)) block[key] = copiedLook[key];
    else delete block[key];
  }
}
function sectionMenu(block, section, e) {
  if (e.target.closest('[contenteditable],input,textarea,select') || busy) return;
  e.preventDefault();
  const box = section.ownerDocument.defaultView.frameElement.getBoundingClientRect();
  canvasMenu(block, { x: box.left + e.clientX, y: box.top + e.clientY });
}
function placePanel(d, point) {
  if (!point) return;
  d.classList.add('section-pop');
  const box = d.getBoundingClientRect();
  d.style.left = Math.max(8, Math.min(innerWidth - box.width - 8, point.x)) + 'px';
  d.style.top = Math.max(8, Math.min(innerHeight - box.height - 8, point.y)) + 'px';
  d.addEventListener('click', (e) => {
    if (
      e.target === d &&
      (e.clientX < d.offsetLeft ||
        e.clientX > d.offsetLeft + d.offsetWidth ||
        e.clientY < d.offsetTop ||
        e.clientY > d.offsetTop + d.offsetHeight)
    )
      d.close();
  });
}
function sizePanel(block) {
  const session = editing;
  const fields = [
    ['sectionWidth', 'Ширина на ПК', 50, 100, '%'],
    ['minHeight', 'Минимальная высота на ПК', 0, 1200, 'px'],
    ['padTop', 'Отступ сверху', 0, 160, 'px'],
    ['padBottom', 'Отступ снизу', 0, 160, 'px'],
    ['phoneWidth', 'Ширина на телефоне', 80, 100, '%'],
    ['phoneHeight', 'Минимальная высота на телефоне', 0, 1200, 'px'],
  ];
  const spacingOptions = [['phonePad', 'Внутренние отступы на телефоне', [8, 16, 24, 32, 48]]];
  if ((listTypes.has(block.type) || block.type.startsWith('x-')) && !['price', 'faq'].includes(block.type))
    spacingOptions.push(['tileGap', 'Расстояние между карточками', [0, 8, 16, 24, 32, 48]]);
  const d = builderDialog(
    'Размеры секции',
    '<form class="size-panel"><p>Высота растёт вместе с содержимым. Пустое поле возвращает настройку темы.</p>' +
      fields
        .map(
          ([key, title, min, max, unit], i) =>
            (i === 4
              ? '<h3>Телефон · до 640 пикселей</h3><p>Если высота не задана, используется общая. Заданный в настройках телефона отступ имеет приоритет.</p>'
              : '') +
            '<label>' +
            title +
            ' · ' +
            unit +
            '<input type="number" step="1" min="' +
            min +
            '" max="' +
            max +
            '" name="' +
            key +
            '" placeholder="Авто" value="' +
            esc(block[key] ?? '') +
            '"></label>',
        )
        .join('') +
      spacingOptions
        .map(
          ([key, title, values]) =>
            '<label>' +
            title +
            ' · px<select name="' +
            key +
            '">' +
            opts([['', 'Авто'], ...values.map((n) => [String(n), String(n)])], block[key] ?? '') +
            '</select></label>',
        )
        .join('') +
      '<div class="actions"><button type="button" data-auto>Сбросить размеры</button><button class="primary">Применить</button></div></form>',
  );
  const form = d.querySelector('form');
  form.querySelector('[data-auto]').onclick = () =>
    form.querySelectorAll('input,select').forEach((input) => (input.value = ''));
  form.onsubmit = (e) => {
    e.preventDefault();
    d.close();
    if (session !== editing || !editor.blocks.includes(block)) return;
    const before = JSON.stringify(block);
    for (const [key] of fields) {
      const input = form.elements.namedItem(key);
      if (input.value === '') delete block[key];
      else block[key] = key.startsWith('pad') ? input.valueAsNumber : String(input.valueAsNumber);
    }
    for (const [key] of spacingOptions) {
      const value = form.elements.namedItem(key).value;
      if (value) block[key] = value;
      else delete block[key];
    }
    if (JSON.stringify(block) !== before) canvasCommit(block);
  };
}
function attachDimensions(section, block, mk) {
  const doc = section.ownerDocument,
    win = doc.defaultView;
  const phone = () => win.innerWidth <= 640;
  mk('Размеры', 'Указать размеры и отступы', () => sizePanel(block));
  section.addEventListener('contextmenu', (e) => sectionMenu(block, section, e));
  for (const horizontal of [true, false]) {
    const handle = doc.createElement('button');
    handle.type = 'button';
    handle.className = 'section-grip ' + (horizontal ? 'resize-x' : 'resize-y');
    const label = horizontal ? 'Ширина' : 'Минимальная высота';
    handle.title = label + ' · тяните или используйте стрелки. Enter — точные размеры';
    handle.setAttribute('aria-label', handle.title);
    const unit = horizontal ? '%' : 'px';
    const icon = horizontal ? '↔' : '↕';
    handle.textContent = icon;
    section.append(handle);
    const key = () =>
      horizontal ? (phone() ? 'phoneWidth' : 'sectionWidth') : phone() ? 'phoneHeight' : 'minHeight';
    const read = () => Number(block[key()] ?? (horizontal ? 100 : section.offsetHeight));
    const clamp = (n) =>
      Math.max(horizontal ? (phone() ? 80 : 50) : 0, Math.min(horizontal ? 100 : 1200, Math.round(n)));
    let drag = null;
    function draw(k, v) {
      section.classList.toggle('has-' + k, v != null);
      if (v == null) section.style.removeProperty('--' + k);
      else section.style.setProperty('--' + k, v + unit);
    }
    function commit(k, value) {
      const i = editor.blocks.indexOf(block);
      if (i < 0 || block[k] === String(value)) return;
      block[k] = String(value);
      draw(k, value);
      active = i;
      doc
        .querySelectorAll('[data-edit-block]')
        .forEach((n) => n.classList.toggle('preview-active', n === section));
      root
        .querySelectorAll('.outline-row')
        .forEach((row) => row.classList.toggle('active', Number(row.dataset.index) === i));
      const prop = root.querySelector('.properties');
      if (prop) prop.innerHTML = '<h2>' + esc(blockTypeName(block.type)) + '</h2>' + blockFields(block);
      markDirty();
      canvasNotice(label + ' · ' + value + ' ' + unit + (phone() ? ' · телефон' : ' · ПК'));
    }
    function cancel() {
      if (!drag) return;
      const prev = drag;
      drag = null;
      draw(prev.key, block[prev.key]);
      handle.textContent = icon;
      section.classList.remove('resizing');
      if (handle.hasPointerCapture(prev.id)) handle.releasePointerCapture(prev.id);
      win.removeEventListener('keydown', escape, true);
    }
    function escape(e) {
      if (e.key === 'Escape') {
        e.preventDefault();
        e.stopImmediatePropagation();
        cancel();
      }
    }
    handle.onpointerdown = (e) => {
      if (busy || drag || e.button !== 0 || !e.isPrimary) return;
      e.preventDefault();
      handle.focus({ preventScroll: true });
      handle.setPointerCapture(e.pointerId);
      const start = read();
      drag = {
        id: e.pointerId,
        x: e.clientX,
        y: e.clientY,
        start,
        key: key(),
        width: section.getBoundingClientRect().width,
        value: start,
      };
      section.classList.add('resizing');
      handle.textContent = start + ' ' + unit;
      win.addEventListener('keydown', escape, true);
    };
    handle.onpointermove = (e) => {
      if (!drag || drag.id !== e.pointerId) return;
      const delta = horizontal ? ((e.clientX - drag.x) * 2 * drag.start) / drag.width : e.clientY - drag.y;
      drag.value = clamp(drag.start + delta);
      draw(drag.key, drag.value);
      handle.textContent = drag.value + ' ' + unit;
    };
    handle.onpointerup = (e) => {
      if (!drag || drag.id !== e.pointerId) return;
      const { key: k, value, start } = drag;
      cancel();
      if (k === key() && value !== start) commit(k, value);
    };
    handle.onpointercancel = handle.onlostpointercapture = cancel;
    handle.onkeydown = (e) => {
      if (drag || busy) return;
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        sizePanel(block);
        return;
      }
      const directions = horizontal ? ['ArrowLeft', 'ArrowRight'] : ['ArrowUp', 'ArrowDown'];
      if (!directions.includes(e.key)) return;
      e.preventDefault();
      const next = clamp(
        read() + (e.key === directions[0] ? -1 : 1) * (horizontal ? 1 : 4) * (e.shiftKey ? 5 : 1),
      );
      if (next !== read()) commit(key(), next);
    };
  }
}
function moveRelative(from, target, after) {
  if (from < 0 || from >= editor.blocks.length || from === target) return;
  const to = target + (after ? 1 : 0) - (from < target ? 1 : 0);
  if (to === from) return;
  revealId = editor.blocks[from].id;
  move(from, to);
}
function showInsertion(el, after) {
  const doc = el.ownerDocument;
  doc
    .querySelectorAll('.insert-before,.insert-after')
    .forEach((node) => node.classList.remove('insert-before', 'insert-after'));
  el.classList.add(after ? 'insert-after' : 'insert-before');
}
function afterCenter(el, e) {
  const r = el.getBoundingClientRect();
  return e.clientY >= r.top + r.height / 2;
}

// Keep pointer capture inside the preview until the user drops or cancels.
// Native HTML drag loses its source when the preview frame is replaced.
function sectionDrag(grip, section, index) {
  const doc = section.ownerDocument,
    win = doc.defaultView;
  let operation = null,
    raf = 0,
    skipClick = false;
  grip.style.touchAction = 'none';
  grip.style.userSelect = 'none';
  grip.addEventListener(
    'click',
    (e) => {
      if (skipClick && e.detail) {
        e.stopImmediatePropagation();
        e.preventDefault();
      }
      skipClick = false;
    },
    true,
  );
  function paint() {
    if (!operation?.moving) return;
    const y = operation.y;
    const speed = y < 52 ? -12 : y > win.innerHeight - 52 ? 12 : 0;
    if (speed) win.scrollBy({ top: speed, behavior: 'instant' });
    const nodes = Array.from(doc.querySelectorAll('[data-edit-block]'));
    let target = nodes.find((node) => y < node.getBoundingClientRect().bottom) || nodes.at(-1);
    if (!target) return;
    const rect = target.getBoundingClientRect();
    const after = y >= rect.top + rect.height / 2;
    if (operation.target !== target || operation.after !== after) {
      operation.target = target;
      operation.after = after;
      doc
        .querySelectorAll('.insert-before,.insert-after')
        .forEach((el) => el.classList.remove('insert-before', 'insert-after'));
      if (target !== section) showInsertion(target, after);
    }
    if (speed && !raf)
      raf = win.requestAnimationFrame(() => {
        raf = 0;
        paint();
      });
  }
  function stop() {
    if (!operation) return;
    const op = operation;
    operation = null;
    skipClick = op.moving;
    if (raf) win.cancelAnimationFrame(raf);
    raf = 0;
    op.target?.classList.remove('insert-before', 'insert-after');
    grip.classList.remove('moving');
    if (grip.hasPointerCapture(op.id)) grip.releasePointerCapture(op.id);
    win.removeEventListener('keydown', escape, true);
    win.removeEventListener('blur', stop);
  }
  function escape(e) {
    if (e.key === 'Escape') {
      e.preventDefault();
      e.stopImmediatePropagation();
      stop();
    }
  }
  grip.onpointerdown = (e) => {
    if (busy || operation || e.button !== 0 || !e.isPrimary) return;
    skipClick = false;
    e.preventDefault();
    grip.focus({ preventScroll: true });
    grip.setPointerCapture(e.pointerId);
    operation = { id: e.pointerId, origin: e.clientY, y: e.clientY, moving: false };
    win.addEventListener('keydown', escape, true);
    win.addEventListener('blur', stop);
  };
  grip.onpointermove = (e) => {
    if (operation?.id !== e.pointerId) return;
    operation.y = e.clientY;
    if (!operation.moving && Math.abs(operation.origin - operation.y) < 5) return;
    operation.moving = true;
    grip.classList.add('moving');
    paint();
  };
  grip.onpointerup = (e) => {
    if (operation?.id !== e.pointerId) return;
    const { target, after, moving } = operation;
    stop();
    if (!moving || !target || busy) return;
    const to = editor.blocks.findIndex((b) => b.id === target.dataset.editBlock);
    // Release pointer capture and let the iframe finish its click before rebuilding it.
    setTimeout(() => {
      if (
        doc.defaultView?.frameElement?.isConnected &&
        to >= 0 &&
        !busy &&
        section.dataset.editBlock === editor?.blocks[index]?.id &&
        target.dataset.editBlock === editor.blocks[to]?.id
      )
        moveRelative(index, to, after);
    }, 0);
  };
  grip.onpointercancel = grip.onlostpointercapture = stop;
}
