'use strict';
const setup = document.querySelector('.login form');
const profile = setup.elements.profile;
const custom = document.querySelector('#setup-custom');
function updateSetup() {
  const industry = setup.elements.content.value === 'industry';
  document.querySelector('#industry-picker').hidden = !industry;
  document.querySelector('#setup-profile').hidden = industry;
  document.querySelector('#industry-preview').href =
    '/admin?industryPreview=' + encodeURIComponent(setup.elements.industry.value);
  document.querySelector('#setup-options').hidden = setup.elements.content.value === 'demo';
  setup.dataset.theme = setup.elements.content.value === 'demo' ? 'blue' : setup.elements.theme.value;
  custom.hidden = profile.value !== 'custom';
  custom.open = !custom.hidden;
  document.querySelector('#setup-summary').textContent = profile.selectedOptions[0].dataset.modules;
}

// The complete form remains available when scripting is disabled.
const guide = document.createElement('div');
guide.className = 'setup-guide';
guide.innerHTML = '<input type="button" value="Пройти по шагам" id="guide-toggle"><p role="status"></p>';
const group = setup.querySelector('.setup-group');
setup.insertBefore(guide, group);
const toggle = guide.querySelector('input');
const options = document.querySelector('#setup-options');
const credentials = Array.from(setup.children).filter((el) => el.matches('label,h2,p,button.primary'));
const guideNav = document.createElement('div');
guideNav.className = 'guide-nav';
guideNav.innerHTML = '<input type="button" value="Назад"><input type="button" value="Далее">';
setup.append(guideNav);
const [back, next] = guideNav.querySelectorAll('input');
const wizard = setup.elements.wizard;
const password = setup.elements.password;
const token = setup.elements.token;
const hasError = !!document.querySelector('.login [role=alert]');
let guided = wizard.value !== 'full';
let stage = guided && hasError ? (setup.elements.content.value === 'demo' ? 1 : 2) : 0;
const note = document.createElement('p');
note.className = 'setup-note';
note.setAttribute('aria-live', 'polite');
setup.elements.content.closest('label').after(note);
const feedback = document.createElement('small');
feedback.id = 'password-help';
feedback.setAttribute('aria-live', 'polite');
password.setAttribute('aria-describedby', feedback.id);
const reveal = document.createElement('input');
reveal.type = 'button';
reveal.className = 'setup-reveal';
reveal.value = 'Показать пароль';
reveal.onclick = () => {
  const show = password.type === 'password';
  password.type = show ? 'text' : 'password';
  reveal.value = show ? 'Скрыть пароль' : 'Показать пароль';
};
password.closest('label').after(feedback, reveal);
credentials.push(feedback, reveal);
function checkPassword() {
  const size = new TextEncoder().encode(password.value).length;
  const message = size < 12 ? 'Добавьте ещё минимум ' + (12 - size) + ' байт.'
    : size > 72 ? 'Сократите пароль на ' + (size - 72) + ' байт.' : '';
  password.setCustomValidity(size ? message : '');
  feedback.textContent = size ? size + ' байт. ' + (message || 'Длина подходит.') : '';
  feedback.className = message ? 'setup-invalid' : '';
}
password.addEventListener('input', checkPassword);
token.addEventListener('input', () => {
  token.value = token.value.trim();
  token.setCustomValidity(token.value && !/^[a-f0-9]{32,64}$/.test(token.value)
    ? 'Вставьте 32–64 символа из кода установки. Допустимы цифры и буквы a–f.' : '');
});
function guidePaint() {
  updateSetup();
  const mode = setup.elements.content.value;
  wizard.value = guided ? 'steps' : 'full';
  note.hidden = guided && stage !== 0;
  note.textContent = {
    clean: 'Одна страница для вашего текста и фотографий.',
    starter: 'Для многостраничного сайта. Дополнительные страницы останутся в черновиках.',
    industry: 'Готовый пример для вашей сферы. Откройте предпросмотр перед выбором.',
    demo: 'Учебный сайт со страницами и фотографиями. Для своего проекта удобнее начать с главной.'
  }[mode];
  const intro = setup.elements.content.closest('label');
  const last = mode === 'demo' ? 1 : 2;
  const done = stage === last;
  const hint = guide.querySelector('p');
  let progress=guide.querySelector('progress');
  if(!progress){
    progress=document.createElement('progress');
    progress.setAttribute('aria-label','Ход установки');
    guide.append(progress);
  }
  progress.hidden=!guided;
  progress.max=last+1;
  progress.value=stage+1;
  toggle.value = guided ? 'Показать всю форму' : 'Пройти по шагам';
  hint.hidden = !guided;
  hint.textContent =
    'Шаг ' +
    (stage + 1) +
    ' из ' +
    (last + 1) +
    ' · ' +
    (done
      ? 'Проверьте выбранный вариант и задайте пароль владельца.'
      : !stage
        ? 'Начните с чистой страницы или примера для вашей отрасли.'
        : mode === 'industry'
          ? 'Введите название. Шаблон уже содержит оформление и разделы.'
          : 'Укажите название, выберите тип сайта и оформление. Модули можно изменить позже.');
  if (guided && done)
    hint.textContent +=
      ' Выбрано — ' +
      setup.elements.content.selectedOptions[0].textContent +
      (mode === 'demo'
        ? ''
        : ' · ' +
          (mode === 'industry' ? setup.elements.industry : profile).selectedOptions[0].textContent +
          ' · ' +
          (setup.elements.name.value.trim() || 'Название по умолчанию'));
  group.hidden = guided && done;
  group.querySelector('legend').textContent = guided ? 'Создание сайта' : '1 · Начало работы';
  intro.hidden = guided && stage !== 0;
  if (guided && stage !== 0) document.querySelector('#industry-picker').hidden = true;
  if (guided && stage === 0) options.hidden = true;
  credentials.forEach((el) => {
    el.hidden = guided && !done;
    if (el.matches('h2')) el.textContent = guided ? 'Доступ владельца' : '2 · Доступ владельца';
  });
  setup.elements.token.disabled = setup.elements.password.disabled = guided && !done;
  guideNav.hidden = !guided;
  back.disabled = stage === 0;
  next.hidden = done;
}
function guideStep(delta) {
  stage += delta;
  guidePaint();
  const field = !guided || stage === 0 ? setup.elements.content : next.hidden ? token : setup.elements.name;
  field.focus({ preventScroll: true });
  guide.scrollIntoView({ block: 'start' });
}
toggle.onclick = () => {
  guided = !guided;
  stage = 0;
  guideStep(0);
};
back.onclick = () => guideStep(-1);
next.onclick = () => guideStep(1);
setup.addEventListener('change', guidePaint);
setup.addEventListener('submit', (e) => {
  if (guided && !next.hidden) {
    e.preventDefault();
    guideStep(1);
  }
});
guidePaint();
