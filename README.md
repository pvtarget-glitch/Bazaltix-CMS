# Bazaltix CMS

[![Проверки](https://github.com/pvtarget-glitch/Bazaltix-CMS/actions/workflows/bazaltix.yml/badge.svg)](https://github.com/pvtarget-glitch/Bazaltix-CMS/actions/workflows/bazaltix.yml)
![PHP 8.2+](https://img.shields.io/badge/PHP-8.2%2B-5b63a5)
![SQLite](https://img.shields.io/badge/SQLite-локальная_база-176088)
[![MIT](https://img.shields.io/badge/license-MIT-087965)](LICENSE.md)

**Визуальная CMS на PHP и SQLite для сайтов услуг, компаний и товарных витрин.** Соберите страницу из блоков, посмотрите результат на разных экранах, сохраните черновик и опубликуйте его, когда всё готово.

[Вся документация](docs/README.md) · [Первый запуск](#первый-запуск) · [Руководство владельца](docs/user/USER-GUIDE.md) · [Установка на хостинге](docs/install/HOSTING.md) · [Разработка](CONTRIBUTING.md) · [История версий](CHANGELOG.md)

**[Скачать последний стабильный выпуск](https://github.com/pvtarget-glitch/Bazaltix-CMS/releases/latest)** · Выберите `bazaltix-cms-vX.Y.Z.zip` в разделе Assets. Там же находятся подпись и контрольные суммы.

Для действующего сайта проверьте исходную версию в [инструкции по обновлению](docs/install/UPDATES.md). Для полной копии из Git нужен перенос в соседнюю папку.

![Редактор страницы с панелью блоков и предпросмотром](https://raw.githubusercontent.com/pvtarget-glitch/Bazaltix-CMS/main/.github/images/editor.jpg)

## Центр уведомлений Hub

Лента показывает действующие заявки при наличии права на их просмотр и отдельные события журнала при наличии права на аудит. Ссылка открывает заявку по идентификатору или раздел безопасности. Данные заявителей остаются в CMS. При блокировке панели чтение через Hub тоже отключается. Веб-сервер должен передавать PHP заголовок Authorization.

Для подключения настройте [единый вход Hub 0.20.0](https://github.com/pvtarget-glitch/Bazaltix-Hub/blob/main/SSO.md) и назначьте локальный аккаунт. Приложение работает самостоятельно без Hub и Notify.

## Что можно собрать

| Задача | Возможности |
|---|---|
| Сайт компании | Шапка и подвал, разделы, меню, общие блоки, темы и отраслевые примеры |
| Сайт услуг | Страницы услуг, цены, формы заявок, ответственные сотрудники и история обращения |
| Товарная витрина | Категории, варианты товаров, фильтры, карточки и запросы о наличии. Корзина покупок и оплата не предусмотрены |
| Работа студии | Роли, черновики, история правок, импорт тем, собственные типы блоков и резервные копии |

| Управление страницами | Витрина товаров |
|:---:|:---:|
| ![Страницы и сводка](https://raw.githubusercontent.com/pvtarget-glitch/Bazaltix-CMS/main/.github/images/panel.jpg) | ![Поиск и фильтры каталога](https://raw.githubusercontent.com/pvtarget-glitch/Bazaltix-CMS/main/.github/images/catalog.jpg) |

## Первый запуск

Нужны PHP 8.2+ с PDO SQLite, GD с WebP, ZipArchive, Fileinfo, Session и Iconv. Для XLSX нужны DOM и XMLReader, для подписанных обновлений — Sodium и Tokenizer. Рекомендуемый лимит памяти PHP — 256 МиБ. Подробнее в [отчёте о производительности](docs/reports/PERFORMANCE-RC3.md).

В установочном ZIP уже есть готовая панель. При переносе с RC4 потребуется [новая папка](docs/install/UPDATE.md). Полная копия из Git содержит также тесты, примеры и исходники редактора.

Для установки скачайте готовый ZIP и распакуйте в отдельную папку. Выполните команды из каталога, содержащего setup.php. Полный репозиторий нужен для разработки.

```bash
php setup.php --web
php -S 127.0.0.1:8080 -t public router.php
```

1. Скопируйте одноразовый код из терминала и откройте [мастер установки](http://127.0.0.1:8080/admin).
2. Выберите чистую страницу, набор черновиков, отраслевой шаблон или демо из 37 страниц.
3. Введите код и задайте пароль владельца. Логин — `owner`.
4. Откройте главную страницу в редакторе и проверьте результат на [локальном сайте](http://127.0.0.1:8080/).

Встроенный сервер PHP предназначен для локального запуска. На хостинге включите HTTPS и направьте корень сайта на `public/`. Каталог `storage/` должен оставаться вне доступа из браузера. Для существующего сайта не запускайте установку повторно.

## Подключение Bazaltix Analytics и Forms

В ветке main после 2.14.3 доступны необязательные параметры окружения PHP. BZ_ANALYTICS_URL и BZ_ANALYTICS_SITE включают отправку событий после согласия в модуле статистики. BZ_FORMS_URL добавляет публичную форму на главную страницу. Без параметров CMS работает самостоятельно. [Настройка и проверка конверсий](https://github.com/pvtarget-glitch/Bazaltix-Analytics/blob/main/INTEGRATIONS.md).

## Документация

- **Владельцу сайта** — [первые шаги](docs/user/USER-GUIDE.md), [заявки](docs/user/CRM.md), [поисковые системы и соцсети](docs/user/SEO.md), [резервные копии](docs/install/BACKUP.md).
- **Разработчику** — [архитектура](docs/developer/ARCHITECTURE.md), [разработка блоков](docs/developer/DEVELOPER.md), [расширения](docs/user/EXTENSIONS.md), [проверки](docs/developer/RELEASE-CHECK.md).
- **Для выпуска** — [сборка и подпись](docs/developer/GITHUB-RELEASES.md), [результаты тестов](docs/reports/TEST-RESULTS.md), [план развития](docs/developer/ROADMAP.md).
- **Для локальной проверки** — [запуск Apache или Nginx с HTTPS, cron и Mailpit в Docker](docs/developer/HOSTING-TESTS.md).

## Обратная связь

Для обычной ошибки [создайте задачу](https://github.com/pvtarget-glitch/Bazaltix-CMS/issues/new) и укажите версию PHP, браузер, шаги и ожидаемый результат. Не прикладывайте пароли, данные клиентов и полную базу сайта. См. [правила участия](CONTRIBUTING.md).

## Лицензия

[MIT](LICENSE.md) · © 2026 pvtarget-glitch. [Состав поставки и внешние зависимости](docs/developer/OPEN-SOURCE.md).

### Необязательный вход через Bazaltix Hub

[Настройка Hub](https://github.com/pvtarget-glitch/Bazaltix-Hub/blob/main/SSO.md) для ветки main требует PDO SQLite, переменные окружения PHP `BAZALTIX_HUB_ORIGIN` и `BAZALTIX_HUB_KEY`. Укажите логин активного сотрудника или `owner` для полного доступа. Если включена двухфакторная защита, используйте обычную форму входа. Успешный вход заменяет текущую сессию CMS во всех вкладках этого браузера на 15 минут. По умолчанию интеграция отключена.

## Выбор Bazaltix Forms в редакторе

1. В [Forms 0.6.0](https://github.com/pvtarget-glitch/Bazaltix-Forms) опубликуйте анкету. Откройте «Поделиться» и скачайте каталог для CMS. Файл содержит все опубликованные формы. Удалите из массива `forms` те, которые редакторам не нужны.
2. Проверьте адрес `origin` и установите доверенный файл `storage/bazaltix-forms.json` вне `public`. Допускается один HTTPS-сервер или локальный HTTP на localhost либо 127.0.0.1 для тестов. Размер до 1 МиБ.
3. Перезагрузите редактор, добавьте блок «Форма заявки» и выберите анкету в списке «Приём заявок». Сохраните и опубликуйте страницу. Предпросмотр показывает название без отправки данных. На сайте проверьте анкету и ссылку под ней.
4. Ответы принимает Forms напрямую. Проверьте тексты согласия в анкете. Локальные настройки хранения и включения форм CMS на внешние анкеты не действуют. Для заказов подключите CRM в Forms и опубликуйте анкету с обязательными именем и телефоном.

Для обновления списка замените каталог и перезагрузите редактор. При удалении файла связанные блоки скрываются. Для возврата к локальной обработке выберите «Встроенная форма CMS» и опубликуйте страницу. Независимая настройка BZ_FORMS_URL для главной страницы остаётся доступной.

**English.** Install a trusted Forms catalog at `storage/bazaltix-forms.json`, reload the editor and select the published form in the request block. Responses go directly to Forms, which handles optional CRM delivery. Remove the catalog to hide linked blocks.
