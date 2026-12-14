<?php
declare(strict_types=1);

final class PageConflict extends RuntimeException {}

function pageRevision(array $row): string
{
    return hash('sha256', j([$row['draft'], $row['published']]));
}

function editorRow(array $row): array
{
    $row['revision'] = pageRevision($row);
    return $row;
}

function checkPageRevision(?array $current, array $request): void
{
    // Older integrations do not send a revision. The bundled editor always does.
    if (!array_key_exists('revision', $request) && empty($request['partial'])) return;
    if (!$current || !is_string($request['revision'] ?? null)
        || !hash_equals(pageRevision($current), $request['revision'])) {
        throw new PageConflict('Страницу изменили или удалили. Ваши правки остались в редакторе.');
    }
}

function checkEditorFields(array $data, array $limits, string $where): void
{
    foreach ($limits as $key => [$name, $max]) {
        $value = $data[$key] ?? '';
        if (is_string($value) && strlen(trim($value)) > $max) {
            throw new RuntimeException("$where. Поле «$name» превышает лимит $max байт. Сократите текст.");
        }
    }
}

function checkEditorList(array $data, string $key, int $max, string $label): void
{
    if (!array_key_exists($key, $data)) return;
    if (!is_array($data[$key]) || count($data[$key]) > $max) {
        throw new RuntimeException("$label. Допустимо до $max. Изменения не сохранены.");
    }
}

function checkPageLimits(array $page): void
{
    checkEditorList($page, 'blocks', 80, 'Блоки страницы');
    checkEditorFields($page, [
        'title'=>['Название',240], 'slug'=>['Адрес',100],
        'seo'=>['SEO-заголовок',240], 'description'=>['Описание',500]
    ], 'Страница');
}

function checkBlockLimits(array $block): void
{
    checkEditorList($block, 'items', 100, 'Элементы блока');
    checkEditorList($block, 'priceIds', 200, 'Цены блока');
    checkEditorFields($block, [
        'title'=>['Заголовок',500], 'text'=>['Текст',16000],
        'alt'=>['Описание изображения',300], 'buttonLabel'=>['Кнопка',100]
    ], 'Блок');
    foreach ($block['items'] ?? [] as $item) {
        if (!is_array($item)) throw new RuntimeException('Некорректный элемент блока.');
        checkEditorFields($item, [
            'title'=>['Заголовок',500], 'text'=>['Текст',5000],
            'alt'=>['Описание изображения',300], 'link'=>['Ссылка',240]
        ], 'Элемент блока');
    }
}
