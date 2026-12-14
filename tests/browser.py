"""Optional Playwright + Chromium UI smoke test (requires working loopback access)."""
import os,subprocess,time,tempfile,shutil,pathlib
from playwright.sync_api import sync_playwright
from admin_layout import check_layout
from release_fixture import release_version
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('storage','__pycache__'))
 (root/'storage').mkdir(mode=0o700,exist_ok=True);shutil.copy2(src/'storage'/'.htaccess',root/'storage'/'.htaccess')
 env=os.environ.copy();base='http://127.0.0.1:18769';subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,env=env,check=True)
 with open(root/'test-http.log','w') as log:
  proc=subprocess.Popen(['php','-S','127.0.0.1:18769','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
  try:
   time.sleep(.5)
   with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium') or shutil.which('chromium-browser'),headless=True,args=['--no-sandbox','--no-proxy-server'])
    page=browser.new_page(viewport={'width':1600,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto(base+'/admin',timeout=8000);page.locator('main.login form input[name=password]').fill('test-only-password-123',timeout=5000);page.locator('main.login form').get_by_role('button',name='Войти',exact=True).click()
    page.locator('aside nav').wait_for(timeout=10000);check_layout(page)
    page.locator('aside nav [data-view=security]').click(timeout=5000)
    token=page.locator('meta[name=csrf-token]').get_attribute('content')
    version_response=page.request.get(base+'/admin?compact=1&api=state',headers={'X-CSRF-Token':token})
    assert version_response.ok, f'Version state HTTP {version_response.status}'
    version_state=version_response.json();assert version_state['version']==release_version
    assert page.evaluate('''async () => {
      const current = await api('state');
      const row = current.pages.find(p => p.published && JSON.stringify(p.published) === JSON.stringify(p.draft));
      if (!row) return false;
      const title = row.published.title;
      row.draft.title += ' changed';
      return row.published.title === title && row.published.blocks !== row.draft.blocks;
    }''')
    expected_footer='v'+version_state['version']+' · '+version_state['storageMode'].upper()
    assert page.locator('aside .side-bottom small').inner_text()==expected_footer
    print('Browser sidebar version matches API: OK',flush=True)
    policy_form=page.locator('#session-policy-form');policy_form.wait_for(timeout=10000)
    assert policy_form.locator('[name=profile]').input_value()=='balanced' and policy_form.locator('[name=protectPrices]').is_checked() and not policy_form.locator('[name=protectEditing]').is_checked();policy_form.get_by_role('button',name='Сохранить политику безопасности').click();proof=page.locator('dialog.step-proof');proof.wait_for();proof.get_by_role('button',name='Отмена').click();page.get_by_text('Операция отменена.',exact=True).wait_for(timeout=5000)
    policy_form.get_by_role('button',name='Сохранить политику безопасности').click();proof.wait_for();proof.locator('[name=password]').fill('test-only-password-123');proof.get_by_role('button',name='Подтвердить').click();page.get_by_text('Политика безопасности сохранена.',exact=True).wait_for(timeout=10000)
    page.locator('aside nav [data-view=prices]').click();page.locator('[data-action=edit-price]').first.click();page.locator('[data-action=save-price]').click();proof.wait_for();proof.locator('[name=password]').fill('test-only-password-123');proof.get_by_role('button',name='Подтвердить').click();page.get_by_text('Прайс обновлён.',exact=True).wait_for(timeout=10000)
    page.locator('aside nav [data-view=security]').click();policy_form.wait_for();page.locator('#trusted-minutes').select_option('5');page.locator('[data-action=trusted-start]').click();proof.wait_for();proof.locator('[name=password]').fill('test-only-password-123');proof.get_by_role('button',name='Подтвердить').click();page.get_by_text('Доверенное редактирование включено.',exact=True).wait_for(timeout=10000);page.locator('#trusted-status').wait_for(state='visible');page.locator('aside nav [data-view=prices]').click();page.locator('[data-action=edit-price]').first.click();page.locator('[data-action=save-price]').click();page.get_by_text('Прайс обновлён.',exact=True).wait_for(timeout=10000);assert not proof.is_visible();page.locator('#trusted-status').click();page.get_by_text('Доверенное редактирование завершено.',exact=True).wait_for(timeout=10000);page.locator('#trusted-status').wait_for(state='hidden');print('Browser trusted editing, price save without repeated proof, countdown and stop: OK',flush=True)
    page.locator('aside nav [data-view=security]').click();policy_form.wait_for();policy_form.locator('[name=profile]').select_option('basic');policy_form.get_by_role('button',name='Сохранить политику безопасности').click();proof.wait_for();proof.locator('[name=password]').fill('test-only-password-123');proof.get_by_role('button',name='Подтвердить').click();page.get_by_text('Политика безопасности сохранена.',exact=True).wait_for(timeout=10000)
    print('Browser session policy, cancellation, exact step-up for price save and reset: OK',flush=True)
    nf=page.locator('#notification-settings-form');nf.wait_for();nf.locator('[name=emailEnabled]').check();nf.locator('[name=email]').fill('synthetic@example.test');nf.locator('button[type=submit]').click();proof.wait_for();proof.locator('[name=password]').fill('test-only-password-123');proof.get_by_role('button',name='Подтвердить').click();page.wait_for_function('() => !busy');page.get_by_text('Настройки оповещений сохранены.',exact=True).wait_for(timeout=10000);assert nf.locator('[name=emailEnabled]').is_checked() and nf.locator('[name=email]').input_value()==''
    nf.locator('[name=emailTransport]').select_option('smtp');nf.locator('[name=smtpPreset]').select_option(label='Яндекс Почта');assert nf.locator('[name=smtpHost]').input_value()=='smtp.yandex.ru';nf.locator('[name=smtpUser]').fill('sender@example.test');nf.locator('[name=smtpFrom]').fill('sender@example.test');nf.locator('[name=smtpPassword]').fill('synthetic-app-secret');nf.locator('button[type=submit]').click();proof.wait_for();proof.locator('[name=password]').fill('test-only-password-123');proof.get_by_role('button',name='Подтвердить').click();page.wait_for_function('() => !busy');page.get_by_text('Настройки оповещений сохранены.',exact=True).wait_for(timeout=10000);assert nf.locator('[name=smtpPassword]').input_value()=='' and nf.locator('[name=smtpUser]').input_value()=='' and nf.locator('[name=smtpHost]').input_value()=='smtp.yandex.ru';print('Browser SMTP preset, confirmed save and hidden password: OK (no delivery)',flush=True)
    nf.locator('[name=emailEnabled]').uncheck();nf.locator('button[type=submit]').click();proof.wait_for();proof.locator('[name=password]').fill('test-only-password-123');proof.get_by_role('button',name='Подтвердить').click();page.wait_for_function('() => !busy');page.get_by_text('Настройки оповещений сохранены.',exact=True).wait_for(timeout=10000)
    print('Browser notification configuration with confirmed save and hidden recipient: OK (no delivery)',flush=True)


    form=page.locator('#password-change-form');form.locator('[name=current]').fill('test-only-password-123');form.locator('[name=new]').fill('new-browser-password-123');form.locator('[name=confirm]').fill('new-browser-password-123');dialog_log=[];dialog_choices=[];
    def handle_dialog(dialog):
     dialog_log.append(dialog.message)
     if dialog_choices and not dialog_choices.pop(0):dialog.dismiss()
     else:dialog.accept()
    page.on('dialog',handle_dialog)
    # The 2FA setup form also contains input[name=password]. Wait for the
    # actual login form, not a password input in the previous admin screen.
    with page.expect_response(lambda r: r.url == base+'/admin?compact=1&api=password-change' and r.request.method == 'POST' and r.status==200, timeout=15000) as changed:
     form.get_by_role('button',name='Изменить пароль').click();proof.wait_for();proof.locator('[name=password]').fill('test-only-password-123');proof.get_by_role('button',name='Подтвердить').click()
    change_response=changed.value
    assert change_response.status == 200, f'Password change HTTP {change_response.status}'
    assert change_response.json().get('ok') is True, 'Password change was not confirmed'
    login_form=page.locator('main.login form')
    login_form.wait_for(state='visible',timeout=15000)
    login_form.locator('input[name=password]').fill('new-browser-password-123')
    with page.expect_response(lambda r: r.url == base+'/admin' and r.request.method == 'POST', timeout=15000) as logged_in:
     login_form.get_by_role('button',name='Войти',exact=True).click()
    login_response=logged_in.value
    assert login_response.status == 303, f'New password login HTTP {login_response.status}; expected redirect 303'
    try:
     page.locator('aside [data-view=pages]').wait_for(state='visible',timeout=15000)
    except Exception as exc:
     # Do not dump page HTML, request bodies, cookies or credentials.
     raise AssertionError(f'Login returned 303 but admin did not render; login form visible={login_form.is_visible()}, JavaScript errors={len(errors)}') from exc
    assert page.locator('aside .side-bottom small').inner_text()==expected_footer
    print('Browser password change and new password login: OK',flush=True)
    page.locator('aside nav [data-view=search]').click()
    search=page.locator('#cms-search');search.fill('стиральных')
    results=page.locator('#cms-search-results')
    home_result=results.locator('.item-row').filter(has=page.get_by_text('Главная',exact=True))
    try:
     home_result.get_by_role('button',name='Редактировать',exact=True).wait_for(timeout=10000)
    except Exception as exc:
     raise AssertionError(f'Search for block heading: {results.inner_text()[:250]}; JavaScript errors={len(errors)}') from exc
    home_result.get_by_role('button',name='Редактировать',exact=True).click()
    page.locator('main h1').filter(has_text='Главная').wait_for(timeout=10000)
    print('Browser search by block heading and opening correct page: OK',flush=True)
    page.locator('aside nav [data-view=trash]').click();assert 'Корзина пуста' in page.locator('main').inner_text();page.locator('aside nav [data-view=help]').click();assert 'Начало работы' in page.locator('main').inner_text();page.locator('aside nav [data-view=pages]').click()
    page.locator('aside nav [data-view=categories]').click();page.locator('[data-action=category-design-open]').first.click();panel=page.locator('[data-scope=category-design]');panel.locator('[data-field=theme]').select_option('green');panel.locator('[data-field=accent]').fill('#12685b');panel.locator('[data-action=category-design-save]').click();page.get_by_text('Оформление категории сохранено.').wait_for(timeout=5000)
    page.locator('[data-action=category-design-open]').first.click();page.locator('[data-action=category-design-reset]').click();page.get_by_text('Категория наследует общий дизайн.').wait_for(timeout=5000)
    page.locator('aside nav [data-view=settings]').click();page.locator('[data-action=slot-move][data-key=footerOrder]').first.click();page.locator('[data-action=save-settings]').click();page.get_by_text('Настройки сохранены.').wait_for(timeout=5000)
    page.locator('aside nav [data-view=media]').click();page.locator('[data-action=library-install]').click();page.get_by_text('Библиотека иллюстраций добавлена.',exact=True).wait_for(timeout=10000);page.locator('#media-use').wait_for(timeout=10000);page.locator('#media-use').select_option('unused');page.locator('[data-action=media-filter]').click();page.locator('.media-grid .media').first.wait_for(timeout=5000)
    page.locator('aside nav [data-view=readiness]').click();page.locator('[data-action=edit-seo]').first.wait_for(timeout=7000);page.locator('[data-action=edit-seo]').first.click();page.locator('#seo-length').wait_for(timeout=5000);page.locator('aside nav [data-view=pages]').click()
    guest=browser.new_page(viewport={'width':390,'height':844});guest.goto(base+'/stiralnye-mashiny');toggle=guest.locator('.mobile-menu-toggle');toggle.wait_for();assert not guest.locator('#main-menu').is_visible();toggle.click();assert guest.locator('#main-menu').is_visible();assert toggle.get_attribute('aria-expanded')=='true';guest.locator('#main-menu a').first.focus();guest.keyboard.press('Escape');assert not guest.locator('#main-menu').is_visible();guest.close()
    page.locator('[data-action=edit]').first.click(timeout=5000);frame=page.frame_locator('#preview');frame.locator('.preview-controls').first.wait_for(timeout=7000);assert frame.locator('.preview-controls').count()==8
    h=frame.locator('[data-edit-field=title]').first;h.fill('Проверка редактора');h.blur();assert page.locator('#dirty-indicator').is_visible();page.locator('[data-action=save]').click();page.get_by_text('Черновик сохранён.').wait_for(timeout=5000);frame.locator('[data-edit-field=title]').first.filter(has_text='Проверка редактора').wait_for(timeout=10000)
    frame.locator('.preview-controls').first.get_by_role('button',name='Переместить ниже').click();frame.locator('.preview-controls').first.get_by_text('Преимущества',exact=False).wait_for(timeout=10000);assert not errors,errors
    page.locator('[data-action=tab][data-tab=history]').click();page.locator('[data-action=history-restore]').first.wait_for(timeout=10000);page.locator('[data-action=tab][data-tab=blocks]').click()
    print('Browser on-demand revision history: OK',flush=True)
    # Audit RC1: exercise real DOM events, independent menu drafts and guard behavior.
    page.locator('[data-action=save]').click();page.get_by_text('Черновик сохранён.').wait_for(timeout=5000)
    token=page.locator('meta[name=csrf-token]').get_attribute('content');cat_ids=[]
    for suffix in ('one','two'):
     response=page.request.post(base+'/admin?api=category-save',headers={'X-CSRF-Token':token},data={'id':'','data':{'title':'Меню '+suffix,'slug':'browser-'+suffix,'enabled':True}})
     assert response.ok,response.text();cat_ids.append(next(c['id'] for c in response.json()['state']['categories'] if c['slug']=='browser-'+suffix))
    page.reload();page.locator('aside nav [data-view=menu]').click();page.locator('[data-action=menu-custom]').click();assert page.locator('#dirty-indicator').is_visible()
    main_label=page.locator('[data-menu-index] [data-field=label]').first;main_label.fill('Проверка главного меню')
    tree1=page.locator('[data-category-tree="'+cat_ids[0]+'"]');tree2=page.locator('[data-category-tree="'+cat_ids[1]+'"]')
    tree1.locator('.node-label').first.fill('Подпись А');tree1.locator('.node-enabled').first.check();tree2.locator('.node-label').first.fill('Подпись Б')
    first_before=tree1.locator('.generated-children > .generated-node').first.get_attribute('data-node');tree1.locator('[data-action=tree-down]').first.click();first_after=tree1.locator('.generated-children > .generated-node').first.get_attribute('data-node');assert first_after!=first_before
    page.locator('[data-action=menu-add]').click();assert main_label.input_value()=='Проверка главного меню';assert tree1.locator('.node-label').first.input_value()=='Подпись А' and tree1.locator('.node-enabled').first.is_checked() and tree2.locator('.node-label').first.input_value()=='Подпись Б';assert tree1.locator('.generated-children > .generated-node').first.get_attribute('data-node')==first_after
    dialog_choices.append(False);page.locator('aside nav [data-view=pages]').click();assert 'несохранённые' in dialog_log[-1].lower();assert page.locator('[data-action=menu-save]').is_visible()
    page.locator('[data-action=menu-save]').click();page.get_by_text('Меню сохранено.').wait_for(timeout=5000);assert page.locator('#dirty-indicator').is_visible() and tree1.locator('.node-label').first.input_value()=='Подпись А' and tree2.locator('.node-label').first.input_value()=='Подпись Б'
    tree1.locator('[data-action=category-menu-save]').click();page.get_by_text('Дерево сохранено.').wait_for(timeout=5000);assert page.locator('#dirty-indicator').is_visible() and tree2.locator('.node-label').first.input_value()=='Подпись Б'
    tree2.locator('[data-action=category-menu-save]').click();page.locator('#dirty-indicator').wait_for(state='hidden',timeout=5000)
    tree2.locator('.node-label').first.fill('Не сохранять');dialog_choices.append(True);page.locator('aside nav [data-view=pages]').click();page.locator('aside nav [data-view=menu]').click();assert tree2.locator('.node-label').first.input_value()=='Подпись Б' and not page.locator('#dirty-indicator').is_visible()
    assert not errors,errors
    print('Browser login, password change, mobile menu, inline editor, independent menu drafts, guard, save/discard: OK')
    page.locator('aside nav [data-view=pages]').click();page.locator('[data-action=edit]').first.click();page.locator('#new-type').select_option('form');page.locator('[data-action=add-block]').click();page.locator('[data-scope=block] [data-field=formName]').check();page.locator('[data-action=publish]').click();page.get_by_text('Страница опубликована.').wait_for(timeout=10000)
    page.frame_locator('#preview').locator('.request-form fieldset').wait_for(timeout=10000)
    assert page.frame_locator('#preview').locator('.request-form input[name=phone]').is_disabled()
    guest=browser.new_page();guest.goto(base);assert guest.locator('.request-form form').count()==0
    if env.get('SERVICE_CMS_STORAGE')!='json':
     page.locator('aside nav [data-view=settings]').click();fields=page.locator('[data-scope=settings]')
     assert not fields.locator('[data-field=provider]').input_value()
     fields.locator('[data-field=formsEnabled]').select_option('yes');page.locator('[data-action=save-settings]').click();proof.wait_for();proof.locator('[name=password]').fill('new-browser-password-123');proof.get_by_role('button',name='Подтвердить').click();page.get_by_text('Настройки сохранены.').wait_for(timeout=10000)
     guest.reload();f=guest.locator('.request-form form');f.wait_for();assert not f.locator('[name=consent]').is_checked();f.locator('[name=phone]').fill('+70000000000');f.locator('[name=name]').fill('Synthetic browser');f.locator('[name=consent]').check();f.get_by_role('button',name='Отправить заявку').click();guest.get_by_text('Заявка принята.',exact=False).wait_for(timeout=10000)
     page.locator('aside nav [data-view=requests]').click();page.get_by_text('Имя: Synthetic browser').wait_for(timeout=10000);page.locator('[data-action=requests-delete]').click();page.get_by_text('Заявок нет.').wait_for(timeout=10000)
     page.locator('aside nav [data-view=settings]').click();page.locator('[data-field=formsEnabled]').select_option('no');page.locator('[data-action=save-settings]').click();proof.wait_for();proof.locator('[name=password]').fill('new-browser-password-123');proof.get_by_role('button',name='Подтвердить').click();page.get_by_text('Настройки сохранены.').wait_for(timeout=10000);guest.goto(base);assert guest.locator('.request-form form').count()==0
     print('Browser forms: block, disabled preview, separate consent, submission, inbox, deletion, global off: OK',flush=True)
    else:print('Browser forms: block and disabled preview OK; SQLite branch requires --release',flush=True)
    guest.close();assert not errors,errors;browser.close()
  finally:proc.terminate();proc.wait()
