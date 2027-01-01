'use strict';
// Progressive enhancement: without JS, all links remain accessible.
const toggle = document.querySelector('.mobile-menu-toggle'),
  menu = document.querySelector('#main-menu');
if (toggle && menu && !menu.closest('.mobileMenu-open')) {
  const narrow = matchMedia('(max-width:850px)');
  const header = toggle.closest('.top');
  const update = (open) => {
    toggle.setAttribute('aria-expanded', String(open));
    header.classList.toggle('mobile-menu-open', open);
  };
  header.classList.add('mobile-menu-ready');
  update(false);
  toggle.addEventListener('click', () => update(toggle.getAttribute('aria-expanded') !== 'true'));
  menu.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && narrow.matches) {
      update(false);
      toggle.focus();
    }
  });
  narrow.addEventListener('change', () => update(false));
}

// First-party metrics with optional self-hosted Analytics after consent.
(() => {
  const choice = document.querySelector('[data-metric-page]');
  if (!choice || window.top !== window || navigator.doNotTrack === '1' || navigator.globalPrivacyControl)
    return;
  const collector = choice.dataset.collector;
  const consent = collector ? 'cms:stats:allow:' + collector : 'cms:stats:allow',
    session = 'cms:stats:day';
  let box,
    active = false;
  function allowed() {
    try {
      return localStorage.getItem(consent) === 'yes';
    } catch {
      return false;
    }
  }
  function info() {
    const day = new Date().toISOString().slice(0, 10);
    let saved;
    try {
      saved = JSON.parse(localStorage.getItem(session));
    } catch {}
    if (saved?.day !== day || !/^[a-f0-9]{32}$/.test(saved?.visitor || '')) {
      const visitor = Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) =>
        b.toString(16).padStart(2, '0'),
      ).join('');
      saved = { day, visitor };
      localStorage.setItem(session, JSON.stringify(saved));
    }
    const payload = { visitor: saved.visitor, page: choice.dataset.metricPage, source: 'direct' };
    if (document.referrer) {
      try {
        const u = new URL(document.referrer);
        payload.source =
          u.origin === location.origin
            ? 'internal'
            : /(^|\.)(google|yandex|bing|ya|duckduckgo)\.[a-z.]+$/i.test(u.hostname)
              ? 'search'
              : /(^|\.)(vk\.com|t\.me|ok\.ru|vk\.ru|facebook\.com|instagram\.com)$/i.test(u.hostname)
                ? 'social'
                : 'referral';
      } catch {}
    }
    const params = new URLSearchParams(location.search);
    for (const key of ['utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term']) {
      const value = params.get(key);
      if (value && /^\p{L}[\p{L}0-9._ -]{0,47}$/u.test(value) && !/[0-9]{7}/.test(value)) {
        payload[key] = value;
        payload.source = 'campaign';
      }
    }
    try {
      const prev = JSON.parse(sessionStorage.getItem('cms:stats:source') || 'null');
      if (
        prev?.visitor === payload.visitor &&
        ['internal', 'direct'].includes(payload.source) &&
        Date.now() - prev.at < 1800000
      )
        Object.assign(payload, prev.data, { page: choice.dataset.metricPage });
    } catch {}
    try {
      sessionStorage.setItem(
        'cms:stats:source',
        JSON.stringify({ visitor: saved.visitor, at: Date.now(), data: payload }),
      );
    } catch {}
    return payload;
  }
  let ticket;
  const visitKey = 'bz.visit.' + collector;
  async function measure(event, payload) {
    if (!collector || !allowed()) return;
    try {
      let visit = JSON.parse(sessionStorage.getItem(visitKey) || 'null');
      if (!visit || Date.now() - visit.at >= 1800000) {
        visit = {id: Array.from(crypto.getRandomValues(new Uint8Array(16)),
          b => b.toString(16).padStart(2, '0')).join('')};
      }
      visit.at = Date.now();
      sessionStorage.setItem(visitKey, JSON.stringify(visit));
      const from = document.referrer && new URL(document.referrer);
      const path = location.pathname.split('/').map(s =>
        !s || /^[a-zA-Z_-][a-zA-Z0-9_-]{0,31}$/.test(s) ? s : '~').join('/').slice(0,160);
      const body = JSON.stringify({sid:visit.id, event:event==='views'?'view':event, path,
        ref:from && from.origin!==location.origin ? from.hostname : '',
        source:payload.utm_source||'', medium:payload.utm_medium||'', campaign:payload.utm_campaign||''});
      const res = await fetch(collector, {method:'POST', body, credentials:'omit',
        redirect:'error', referrerPolicy:'no-referrer', keepalive:true});
      if (event==='views' && res.ok && allowed()) ticket = res.headers.get('X-Visit');
    } catch {}
  }
  window.addEventListener('message', e => {
    if (e.data!=='bz.forms.visit' || !ticket || !allowed() || !e.ports[0]) return;
    const frame = Array.from(document.querySelectorAll('iframe[data-bz-forms]')).find(f=>f.contentWindow===e.source);
    if (frame && frame.contentWindow===e.source && new URL(frame.src).origin===e.origin)
      e.ports[0].postMessage(ticket);
  });
  function send(event) {
    if (!allowed()) return;
    try {
      const payload = info();
      measure(event, payload);
      fetch('/?cms-event=1', {
        method: 'POST',
        headers: { 'X-CMS-Metric': '1', 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...payload, event }),
        keepalive: true,
        referrerPolicy: 'no-referrer',
      }).catch(() => {});
    } catch {}
  }
  function start() {
    if (active) return;
    active = true;
    send('views');
    document.addEventListener(
      'click',
      (e) => {
        const a = e.target.closest('a[href]');
        if (!a) return;
        if (a.protocol === 'tel:') send('calls');
        else if (['t.me', 'wa.me'].includes(a.hostname)) send('chats');
      },
      true,
    );
    document.addEventListener(
      'formdata',
      (e) => {
        if (!allowed() || !e.target.matches('.request-form form')) return;
        try {
          e.formData.set('metrics', JSON.stringify(info()));
        } catch {}
      },
      true,
    );
  }
  function ask() {
    if (box) {
      box.remove();
      box = null;
      return;
    }
    box = document.createElement('aside');
    box.className = 'metric-prompt';
    box.setAttribute('aria-label', 'Статистика сайта');
    box.innerHTML =
      '<strong>Разрешить статистику сайта?</strong><p>Запомним ваш выбор. С вашего согласия будем считать просмотры, нажатия и заявки, а также учитывать источник перехода. Случайный код браузера меняется каждый день. Выбор можно изменить внизу страницы. <a href="/legal#privacy">Политика</a></p><div><button type="button" value="yes">Разрешить</button><button type="button" value="no">Отказаться</button></div>';
    if (collector) box.querySelector('p').prepend(
      'Bazaltix Analytics получит путь страницы, источник, UTM и события. Встроенная форма может связать визит с созданием и выполнением заказа. ');
    box.onclick = (e) => {
      if (!e.target.matches('button')) return;
      const value = e.target.value;
      box.remove();
      box = null;
      try {
        localStorage.setItem(consent, value);
        if (value === 'yes') {
          if (active && collector && !ticket) send('views');
          else start();
        }
        else {
          ticket = null;
          sessionStorage.removeItem(visitKey);
          localStorage.removeItem(session);
          sessionStorage.removeItem('cms:stats:source');
        }
      } catch {}
    };
    document.body.append(box);
  }
  try {
    if (!localStorage.getItem(consent)) ask();
    else if (allowed()) start();
    choice.hidden = false;
    choice.onclick = ask;
  } catch {}
})();

for (const panel of document.querySelectorAll('.extension-filter')) {
  const box = panel.parentElement;
  const rows = [...box.querySelectorAll('.extension-row')];
  const search = panel.querySelector('input');
  const sort = panel.querySelector('select');
  panel.hidden = false;
  search?.addEventListener('input', () => {
    const term = search.value.trim().toLocaleLowerCase('ru');
    let count = 0;
    for (const row of rows) {
      row.hidden = !row.textContent.toLocaleLowerCase('ru').includes(term);
      if (!row.hidden) count++;
    }
    panel.querySelector('span').textContent = term ? 'Найдено — ' + count : '';
  });
  sort?.addEventListener('change', () => {
    const ordered = rows.slice();
    if (sort.value) {
      const collator = new Intl.Collator('ru', { numeric: true, sensitivity: 'base' });
      const title = row => row.firstElementChild.textContent;
      const direction = sort.value === 'asc' ? 1 : -1;
      ordered.sort((a,b) => direction * collator.compare(title(a),title(b)));
    }
    box.append(...ordered);
  });
}
