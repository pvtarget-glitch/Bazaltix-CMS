// Convert between saved Unicode runs and one style mask per character.
function canvasMasks(target, k) {
  const masks = Array.from(target[k] || '', () => 0);
  for (const [a, b, v] of target[k + 'Marks'] || []) masks.fill(v, a, b);
  return masks;
}
function canvasRuns(masks) {
  const runs = [];
  for (let i = 0; i < masks.length;) {
    const v = masks[i],
      start = i++;
    while (i < masks.length && masks[i] === v) i++;
    if (v) runs.push([start, i, v]);
  }
  return runs;
}
function canvasText(target, key, value) {
  const marks = key + 'Marks';
  if (target[marks] && target[key] !== value) {
    const before = Array.from(target[key]),
      after = Array.from(value),
      m = canvasMasks(target, key);
    let a = 0,
      b = 0;
    while (a < before.length && before[a] === after[a]) a++;
    while (
      b < Math.min(before.length, after.length) - a &&
      before[before.length - 1 - b] === after[after.length - 1 - b]
    )
      b++;
    const middle = Array(after.length - a - b).fill(a && m[a - 1] === m[before.length - b] ? m[a - 1] : 0);
    const runs = canvasRuns([...m.slice(0, a), ...middle, ...m.slice(before.length - b)]);
    if (runs.length) target[marks] = runs;
    else delete target[marks];
  }
  target[key] = value;
}
function canvasToolbar(doc) {
  const bar = doc.createElement('div');
  bar.className = 'canvas-format';
  bar.hidden = true;
  bar.innerHTML =
    '<button data-bit="1" title="Полужирный"><strong>Ж</strong></button><button data-bit="2" title="Курсив"><em>К</em></button><button data-bit="4" title="Подчеркнуть"><u>Ч</u></button><button data-bit="0">Снять</button>';
  doc.body.append(bar);
  let rangeData;
  doc.addEventListener('selectionchange', () => {
    const s = doc.getSelection();
    bar.hidden = true;
    rangeData = null;
    if (!s?.rangeCount || s.isCollapsed) return;
    const r = s.getRangeAt(0),
      n = r.commonAncestorContainer;
    const el = (n.nodeType === 1 ? n : n.parentElement)?.closest('[data-edit-field]');
    if (!el?.isContentEditable) return;
    const block = editor.blocks.find((x) => x.id === el.closest('[data-edit-block]').dataset.editBlock);
    if (!block || block.globalId) return;
    const item = el.dataset.editItem;
    const target = item === undefined ? block : block.items[Number(item)],
      key = el.dataset.editField;
    if (!target) return;
    const prefix = r.cloneRange();
    prefix.selectNodeContents(el);
    prefix.setEnd(r.startContainer, r.startOffset);
    const start = Array.from(prefix.toString()).length,
      end = start + Array.from(r.toString()).length;
    if (start >= end || end > Array.from(target[key]).length) return;
    rangeData = { target, key, start, end, el };
    const box = r.getBoundingClientRect();
    bar.hidden = false;
    bar.style.left =
      Math.max(3, Math.min(box.left, doc.documentElement.clientWidth - bar.offsetWidth - 5)) + 'px';
    bar.style.top = Math.max(2, box.top > 46 ? box.top - 44 : box.bottom + 3) + 'px';
  });
  bar.addEventListener('pointerdown', (e) => e.preventDefault());
  bar.onclick = (e) => {
    const btn = e.target.closest('button');
    if (!btn || !rangeData) return;
    const { target, key, start, end, el } = rangeData,
      bit = Number(btn.dataset.bit);
    const masks = canvasMasks(target, key);
    const remove = masks.slice(start, end).every((v) => v & bit);
    for (let i = start; i < end; i++) masks[i] = !bit ? 0 : remove ? masks[i] & ~bit : masks[i] | bit;
    const runs = canvasRuns(masks);
    if (runs.length > 128) {
      canvasNotice('', 'В этом поле уже много выделений. Снимите часть оформления.');
      return;
    }
    if (runs.length) target[key + 'Marks'] = runs;
    else delete target[key + 'Marks'];
    bar.hidden = true;
    doc.getSelection().removeAllRanges();
    el.blur();
    inlineEditing = false;
    touch();
    refreshPreview();
  };
}
function canvasCommit(block) {
  active = editor.blocks.indexOf(block);
  if (active < 0) return;
  touch();
  render();
}
function canvasImage(block, item = block) {
  let selected = item.image || '';
  const d = builderDialog(
    'Фото и описание',
    '<div class="canvas-images"></div><form><label>Описание изображения<input maxlength="300" value="' +
      esc(item.alt || '') +
      '"></label><div class="actions"><button type="submit" class="primary">Применить</button><button type="button" data-clear>Убрать фото</button></div></form>' +
      (can('media')
        ? '<label>Загрузить в медиатеку<input type="file" accept="image/jpeg,image/png,image/webp"></label>'
        : '') +
      '<p role="status"></p>',
  );
  const list = d.querySelector('.canvas-images'),
    alt = d.querySelector('form input'),
    status = d.querySelector('[role=status]');
  function draw() {
    list.innerHTML =
      state.media
        .map(
          (m, i) =>
            '<button type="button" data-media-i="' +
            i +
            '" aria-pressed="' +
            (m.path === selected) +
            '"><img loading="lazy" src="' +
            esc(m.path) +
            '" alt=""><span>' +
            esc(m.title) +
            '</span></button>',
        )
        .join('') || '<p>Пока нет изображений.</p>';
  }
  draw();
  list.onclick = (e) => {
    const btn = e.target.closest('button');
    if (!btn) return;
    const m = state.media[Number(btn.dataset.mediaI)];
    if (selected !== m.path) alt.value = m.title || '';
    selected = m.path;
    draw();
  };
  function apply() {
    item.image = selected;
    item.alt = selected ? alt.value : '';
    d.close();
    canvasCommit(block);
  }
  d.querySelector('form').onsubmit = (e) => {
    e.preventDefault();
    apply();
  };
  d.querySelector('[data-clear]').onclick = () => {
    selected = '';
    apply();
  };
  const file = d.querySelector('[type=file]');
  if (file)
    file.onchange = async () => {
      if (!file.files[0]) return;
      const form = new FormData();
      form.append('image', file.files[0]);
      form.append('folder', 'Страницы');
      file.disabled = true;
      status.textContent = 'Загружаем…';
      d.querySelectorAll('button').forEach((b) => (b.disabled = true));
      try {
        const r = await api('upload', form);
        state = r.state;
        mediaUsageFailed = false;
        releaseReport = null;
        selected = r.media.path;
        alt.value = r.media.title || '';
        draw();
        status.textContent = 'Фото загружено. Нажмите «Применить».';
        list.querySelector('[aria-pressed=true]')?.scrollIntoView({ block: 'nearest' });
      } catch (err) {
        status.textContent = err.message;
      } finally {
        file.disabled = false;
        d.querySelectorAll('button').forEach((b) => (b.disabled = false));
      }
    };
}
function canvasLink(block, item = null) {
  const value = item ? item.link : block.buttonHref;
  const d = builderDialog(
    item ? 'Ссылка карточки' : 'Кнопка секции',
    '<form>' +
      (item
        ? ''
        : '<label>Текст кнопки<input name="label" maxlength="100" value="' +
          esc(block.buttonLabel || '') +
          '"></label>') +
      '<label>Выбрать страницу<select><option value="">' +
      (item ? 'Без ссылки' : 'Звонок по телефону сайта') +
      '</option>' +
      state.pages
        .filter((p) => p.published)
        .map((p) => '<option value="' + esc(path(p.published)) + '">' + esc(p.published.title) + '</option>')
        .join('') +
      '</select></label><label>Или ввести путь на сайте<input name="href" maxlength="240" placeholder="/kontakty" value="' +
      esc(value || '') +
      '"></label><p>Оставьте адрес пустым, чтобы ' +
      (item ? 'снять ссылку.' : 'вернуть звонок.') +
      '</p><button class="primary">Готово</button></form>',
  );
  const form = d.querySelector('form'),
    href = form.elements.href,
    picker = form.querySelector('select');
  picker.value = value || '';
  picker.onchange = () => {
    href.value = picker.value;
    href.setCustomValidity('');
  };
  href.oninput = () => {
    href.setCustomValidity('');
    picker.value = href.value;
  };
  form.onsubmit = (e) => {
    e.preventDefault();
    const url = href.value.trim();
    if (url && !/^\/(?:[a-z0-9-]+\/)*[a-z0-9-]*$/.test(url)) {
      href.setCustomValidity('Укажите внутренний путь, например /kontakty');
      href.reportValidity();
      return;
    }
    if (item) item.link = url;
    else {
      block.buttonLabel = form.elements.label.value.trim();
      if (url) block.buttonHref = url;
      else delete block.buttonHref;
    }
    d.close();
    canvasCommit(block);
  };
}
const canvasKeys =
  'layout bg spacing width variant columns titleSize textSize textAlign titleColor textColor maxBody minHeight tileGap fill phoneHeight phonePad phoneCols phoneAlign phoneTitle padTop padBottom sectionWidth phoneWidth'.split(
    ' ',
  );
let copiedLook = null;
function canvasNotice(text, err = '') {
  if (!canvasWide) return flash(text, err);
  const el = root.querySelector('.canvas-status');
  if (el) el.textContent = err || text;
}
function canvasMenu(block, point = null) {
  const pos = editor.blocks.indexOf(block);
  const action = (op, title, disabled = false) =>
    '<button type="button" data-op="' + op + '" ' + (disabled ? 'disabled' : '') + '>' + title + '</button>';
  const d = builderDialog(
    'Секция · ' + blockTypeName(block.type),
    '<div class="canvas-options">' +
      action('measure', 'Настроить размеры') +
      action('copy', 'Копировать оформление') +
      action('paste', 'Применить оформление', !copiedLook) +
      (copiedLook
        ? '<div class="style-parts"><small>Перенести отдельно</small>' +
          Object.entries(lookParts)
            .map(([k, [name]]) => action(k, name))
            .join('') +
          '</div>'
        : '') +
      action('reset', 'Вернуть отступы темы') +
      action('save', 'Сохранить в «Мои секции»') +
      '<div class="section-order">' +
      action('up', 'Выше', !pos) +
      action('down', 'Ниже', pos === editor.blocks.length - 1) +
      action('duplicate', 'Дублировать') +
      '</div></div>',
  );
  placePanel(d, point);
  d.querySelector('.canvas-options').onclick = async (e) => {
    const op = e.target.dataset.op;
    if (!op) return;
    d.close();
    if (!editor?.blocks.includes(block)) return;
    if (op === 'measure') return sizePanel(block);
    if (op === 'up' || op === 'down') return move(pos, pos + (op === 'up' ? -1 : 1));
    if (op === 'duplicate') {
      if (!canAddBlock()) return;
      const copy = clone(block);
      copy.id = uid();
      editor.blocks.splice(pos + 1, 0, copy);
      revealId = copy.id;
      return canvasCommit(copy);
    }
    if (lookParts[op] && copiedLook) {
      copyPart(block, lookParts[op][1]);
      return canvasCommit(block);
    }
    if (op === 'copy') {
      copiedLook = Object.fromEntries(
        canvasKeys.filter((k) => Object.hasOwn(block, k)).map((k) => [k, block[k]]),
      );
      canvasNotice('Оформление скопировано. Выберите другую секцию.');
      return;
    }
    if (op === 'save') {
      const title = prompt('Название секции', block.title || blockTypeName(block.type))?.trim();
      if (!title) return;
      busy = true;
      try {
        await mutate('template-save', '', {
          title,
          page: { title, slug: 'section', category: '', blocks: [clone(block)] },
        });
        canvasNotice('Секция сохранена. Открыть её можно через «Мои секции».');
      } catch (err) {
        canvasNotice('', err.message);
      } finally {
        busy = false;
      }
      return;
    }
    if (op === 'reset') {
      delete block.padTop;
      delete block.padBottom;
    }
    if (op === 'paste' && copiedLook) {
      copyPart(block, canvasKeys);
    }
    canvasCommit(block);
  };
}
function mySections() {
  const saved = state.templates.filter((t) => t.blocks.length === 1 && !t.blocks[0].globalId);
  const available = new Map(availableBlockTypes());
  const d = builderDialog(
    'Мои секции',
    '<p>Вставляется независимая копия после выбранного блока. Здесь также видны шаблоны из одного блока.</p><div class="canvas-options">' +
      (saved
        .map(
          (t, i) =>
            '<button data-insert="' +
            i +
            '" ' +
            (available.has(t.blocks[0].type) ? '' : 'disabled') +
            '>' +
            esc(t.title) +
            ' · ' +
            esc(blockTypeName(t.blocks[0].type)) +
            '</button>',
        )
        .join('') || '<p>Откройте меню «Стиль и копия» над секцией и выберите сохранение.</p>') +
      '</div>',
  );
  d.querySelector('.canvas-options').onclick = (e) => {
    const i = e.target.dataset.insert;
    if (i === undefined) return;
    d.close();
    if (!canAddBlock()) return;
    const b = { ...clone(saved[Number(i)].blocks[0]), id: uid() };
    active = Math.min(active + 1, editor.blocks.length);
    editor.blocks.splice(active, 0, b);
    touch();
    render();
    revealSection();
  };
}
function bindCanvasSection(section, block, mk) {
  if (block.globalId || ['space', 'divider', 'form'].includes(block.type)) return;
  const doc = section.ownerDocument;
  attachDimensions(section, block, mk);
  mk('Фото', 'Выбрать фото секции', () => canvasImage(block));
  mk('Стиль и копия', 'Оформление и сохранение секции', () => canvasMenu(block));
  function clickable(el, title, action) {
    if (!el) return;
    el.title = title;
    el.tabIndex = 0;
    el.classList.add('canvas-target');
    el.addEventListener('click', (e) => {
      e.preventDefault();
      e.stopPropagation();
      action();
    });
    el.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        action();
      }
    });
  }
  clickable(section.querySelector('.section-image,.visual'), 'Заменить изображение', () =>
    canvasImage(block),
  );
  if (['hero', 'call', 'promo', 'contacts'].includes(block.type))
    clickable(section.querySelector('.cta'), 'Настроить кнопку', () => canvasLink(block));
  section.querySelectorAll('[data-local-tile]').forEach((tile) => {
    const item = block.items[Number(tile.dataset.localTile)];
    if (!item) return;
    const photo = tile.querySelector('img');
    if (photo) clickable(photo, 'Заменить изображение', () => canvasImage(block, item));
    const link = tile.querySelector('.more');
    if (link) clickable(link, 'Настроить ссылку', () => canvasLink(block, item));
    const extra = (name, action) => {
      const button = doc.createElement('button');
      button.type = 'button';
      button.className = 'canvas-extra';
      button.textContent = name;
      button.onclick = action;
      tile.append(button);
    };
    if (!photo) extra('+ Фото', () => canvasImage(block, item));
    if (!link) extra('+ Ссылка', () => canvasLink(block, item));
  });
  for (const side of ['Top', 'Bottom']) {
    const key = 'pad' + side,
      prop = 'padding' + side,
      top = side === 'Top';
    const grip = doc.createElement('button');
    grip.type = 'button';
    grip.className = 'canvas-pad ' + side;
    grip.textContent = '↕';
    grip.title = (top ? 'Верхний' : 'Нижний') + ' отступ · тяните или используйте стрелки';
    grip.setAttribute('aria-label', grip.title);
    section.append(grip);
    section.style.position = 'relative';
    const read = () => Math.round(doc.defaultView.getComputedStyle(section)[prop].replace('px', ''));
    const clamp = (v) => Math.min(160, Math.max(0, Math.round(v)));
    let drag;
    const disabled = () => block.phonePad && doc.defaultView.innerWidth <= 640;
    const commit = (value) => {
      if (block[key] === value) return;
      block[key] = value;
      section.style[prop] = value + 'px';
      grip.textContent = '↕';
      markDirty();
      section.style.setProperty('--' + key, value + 'px');
      section.classList.add('has-' + key);
      section.style[prop] = '';
    };
    grip.onpointerdown = (e) => {
      if (disabled()) {
        canvasNotice('Отступ задан в «На телефоне». Выберите «Авто», чтобы менять его перетаскиванием.');
        return;
      }
      e.preventDefault();
      grip.setPointerCapture(e.pointerId);
      drag = { y: e.clientY, start: read() };
      grip.textContent = drag.start + ' px';
    };
    grip.onpointermove = (e) => {
      if (!drag) return;
      const value = clamp(drag.start + (e.clientY - drag.y));
      section.style[prop] = value + 'px';
      grip.textContent = value + ' px';
    };
    grip.onpointerup = () => {
      const value = read();
      if (drag && value !== drag.start) commit(value);
      grip.textContent = '↕';
      section.style[prop] = '';
      drag = null;
    };
    grip.onpointercancel = grip.onlostpointercapture = () => {
      drag = null;
      grip.textContent = '↕';
      section.style[prop] = '';
    };
    grip.onkeydown = (e) => {
      if (disabled() || !['ArrowUp', 'ArrowDown'].includes(e.key)) return;
      e.preventDefault();
      commit(clamp(read() + (e.key === 'ArrowUp' ? 4 : -4)));
    };
  }
}
function canvasTools() {
  return (
    '<button type="button" data-canvas="library">Мои секции</button><button type="button" data-canvas="wide">' +
    (canvasWide ? 'Свернуть редактор' : 'Развернуть редактор') +
    '</button>' +
    (canvasWide
      ? '<button type="button" data-canvas="insert">+ Секция</button><button type="button" data-canvas="undo">Отменить</button><button type="button" data-canvas="save" class="primary">Сохранить черновик</button><small role="status" class="canvas-status"></small>'
      : '')
  );
}
let canvasWide = false;
function closeCanvas() {
  if (canvasWide && view === 'editor') {
    canvasWide = false;
    render();
  }
}
root.addEventListener('click', (e) => {
  const action = e.target.closest('[data-canvas]')?.dataset.canvas;
  if (!action || busy || view !== 'editor') return;
  if (action === 'wide') {
    canvasWide = !canvasWide;
    render();
  }
  if (action === 'library') mySections();
  if (action === 'insert') openSections(active);
  if (action === 'undo') historyStep(false, true);
  if (action === 'save') {
    canvasWide = false;
    render();
    root.querySelector('[data-action=save]')?.click();
  }
});
function canvasEscape(e) {
  if (e.key === 'Escape' && !document.querySelector('dialog[open]')) closeCanvas();
}
document.addEventListener('keydown', canvasEscape);
function canvasStyle(doc) {
  const s = doc.createElement('style');
  s.textContent = `
 .section-grip{position:absolute;background:#2257bd;color:white;border:2px solid white;box-shadow:0 1px 5px #16387840;border-radius:20px;min-width:28px;height:26px;z-index:6;touch-action:none;user-select:none;white-space:nowrap;opacity:.65;font:600 13px system-ui}
 .section-grip.resize-x{right:-6px;top:50%;transform:translateY(-50%);cursor:ew-resize}
 .section-grip.resize-y{right:12%;bottom:-6px;cursor:ns-resize}
 .section:hover .section-grip,.section-grip:focus,.section.resizing .section-grip{opacity:1}
 .section.resizing{outline:2px dashed #2159cb;outline-offset:1px}
 .insert-before,.insert-after{outline:2px dashed #2668d4;outline-offset:1px}
 .insert-before{box-shadow:0 -6px 0 #2668d4!important}
 .insert-after{box-shadow:0 6px 0 #2668d4!important}
 .canvas-format{position:fixed;z-index:2000;display:flex;gap:3px;padding:4px;background:#172d4e;border-radius:9px;box-shadow:0 4px 18px #12284444}
 .canvas-format[hidden]{display:none}
 .canvas-format button,.canvas-extra,.canvas-pad{cursor:pointer;background:white;color:#1b437d;border:1px solid #b5c8ef;border-radius:5px;font:13px system-ui;padding:5px 9px}
 .canvas-format button:hover,.canvas-extra:hover,.canvas-pad:hover{background:#e2ecff}
 .canvas-extra{display:inline-block;margin:5px 3px 0 0;font-size:12px;padding:4px 6px}
 .canvas-target{cursor:pointer!important;pointer-events:auto!important}
 .canvas-target:hover{outline:2px dashed #245cca;outline-offset:3px}
 .canvas-pad{position:absolute;left:50%;transform:translateX(-50%);z-index:5;min-width:42px;padding:0 8px;line-height:18px;font-size:12px;cursor:ns-resize;touch-action:none;user-select:none;opacity:.5}
 .canvas-pad.Top{top:-5px}.canvas-pad.Bottom{bottom:-5px}
 .section:hover .canvas-pad,.canvas-pad:focus{opacity:1}
 `;
  doc.head.append(s);
  doc.addEventListener('keydown', canvasEscape);
  canvasToolbar(doc);
}
