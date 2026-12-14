<?php
declare(strict_types=1);

const SHEET_FIELDS = [
    "sku" => "Артикул",
    "title" => "Название",
    "price" => "Цена",
    "old" => "Старая цена",
    "stock" => "Наличие",
    "group" => "Адрес категории",
    "published" => "Опубликован",
    "slug" => "Адрес",
    "parent" => "Артикул модели",
    "label" => "Вариант",
    "popular" => "Популярный",
    "new" => "Новинка",
    "text" => "Описание",
    "specs" => "Характеристики",
    "seo" => "SEO-заголовок",
    "description" => "Описание для поиска",
];
function sheetRows(array $c): Generator
{
    yield array_values(SHEET_FIELDS);
    $groups = array_column($c["groups"], "slug", "id");
    foreach ($c["items"] as $r) {
        $r["group"] = $groups[$r["group"]] ?? "";
        foreach (["published", "popular", "new"] as $key) {
            $r[$key] = $r[$key] ? "Да" : "Нет";
        }
        foreach (
            array_merge([$r], array_map(fn($v) => $v + ["parent" => $r["sku"]], $r["variants"] ?? []))
            as $row
        ) {
            $row["stock"] = PRODUCT_STOCK[$row["stock"]];
            yield array_map(fn($key) => $row[$key] ?? "", array_keys(SHEET_FIELDS));
        }
    }
}
function sheetCsvCell(string $v): string
{
    return preg_match("/^[=+@'\\-\\t\\r\\n]/u", $v) ? "'" . $v : $v;
}
function sheetExport(array $c, string $format): never
{
    if ($format === "csv") {
        header("Content-Type: text/csv; charset=utf-8");
        header('Content-Disposition: attachment; filename="products.csv"');
        $f = fopen("php://output", "wb");
        fwrite($f, "\xEF\xBB\xBF");
        foreach (sheetRows($c) as $row) {
            fputcsv($f, array_map("sheetCsvCell", $row), ";", '"', "", "\r\n");
        }
        fclose($f);
        exit();
    }
    if ($format !== "xlsx" || !class_exists("ZipArchive")) {
        throw new RuntimeException("Для XLSX нужен PHP ZIP.");
    }
    $tmp = tempnam(ROOT . "/storage", "sheet-");
    if (!$tmp) {
        throw new RuntimeException("Не удалось создать таблицу.");
    }
    try {
        $z = new ZipArchive();
        if ($z->open($tmp, ZipArchive::OVERWRITE) !== true) {
            throw new RuntimeException("Не удалось открыть XLSX.");
        }
        $ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main";
        $rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships";
        $rels =
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="' .
            $rel .
            "/";
        $z->addFromString(
            "[Content_Types].xml",
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
        );
        $z->addFromString(
            "_rels/.rels",
            $rels . 'officeDocument" Target="xl/workbook.xml"/></Relationships>',
        );
        $z->addFromString(
            "xl/_rels/workbook.xml.rels",
            $rels . 'worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
        );
        $z->addFromString(
            "xl/workbook.xml",
            '<workbook xmlns="' .
                $ns .
                '" xmlns:r="' .
                $rel .
                '"><sheets><sheet name="Товары" sheetId="1" r:id="rId1"/></sheets></workbook>',
        );
        $xml =
            '<worksheet xmlns="' .
            $ns .
            '"><cols><col min="1" max="16" width="23" customWidth="1"/></cols><sheetData>';
        foreach (sheetRows($c) as $i => $row) {
            $n = $i + 1;
            $xml .= '<row r="' . $n . '">';
            foreach ($row as $k => $v) {
                if ($v === "") {
                    continue;
                }
                $cell = '<c r="' . chr(65 + $k) . $n . '"';
                $xml .=
                    $i && in_array($k, [2, 3], true)
                        ? $cell . "><v>" . $v . "</v></c>"
                        : $cell .
                            ' t="inlineStr"><is><t xml:space="preserve">' .
                            htmlspecialchars($v, ENT_XML1 | ENT_DISALLOWED | ENT_QUOTES, "UTF-8") .
                            "</t></is></c>";
            }
            $xml .= "</row>";
        }
        if (
            !$z->addFromString("xl/worksheets/sheet1.xml", $xml . "</sheetData></worksheet>") ||
            !$z->close()
        ) {
            throw new RuntimeException("Ошибка записи XLSX.");
        }
        header("Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet");
        header('Content-Disposition: attachment; filename="products.xlsx"');
        readfile($tmp);
    } finally {
        unlink($tmp);
    }
    exit();
}
function sheetXml(ZipArchive $zip, string $path, string $element): Generator
{
    $size = $zip->statName($path)["size"] ?? 0;
    if (!$size || $size > 8_000_000) {
        throw new RuntimeException("Проверьте размер и структуру XLSX.");
    }
    $xml = $zip->getFromName($path, $size + 1);
    if (
        !$xml ||
        strlen($xml) !== $size ||
        str_contains($xml, "\0") ||
        stripos($xml, "<!DOCTYPE") !== false ||
        !preg_match("//u", $xml)
    ) {
        throw new RuntimeException("Недопустимый XML в XLSX.");
    }
    $old = libxml_use_internal_errors(true);
    $reader = new XMLReader();
    try {
        libxml_clear_errors();
        if (!$reader->XML($xml, "UTF-8", LIBXML_NONET)) {
            throw new RuntimeException("Не удалось открыть XML.");
        }
        while ($reader->read()) {
            if ($reader->nodeType === XMLReader::DOC_TYPE) {
                throw new RuntimeException("Недопустимый XML.");
            }
            if ($reader->nodeType !== XMLReader::ELEMENT || $reader->localName !== $element) {
                continue;
            }
            if (strlen($reader->readOuterXml()) > 100000) {
                throw new RuntimeException("Слишком длинная строка XLSX.");
            }
            $node = $reader->expand();
            if (!$node) {
                throw new RuntimeException("Ошибка чтения строки.");
            }
            yield $node;
        }
        if (libxml_get_errors()) {
            throw new RuntimeException("Ошибка структуры XML в XLSX.");
        }
    } finally {
        $reader->close();
        libxml_clear_errors();
        libxml_use_internal_errors($old);
    }
}
function sheetString(DOMElement $node): string
{
    $v = "";
    foreach ($node->getElementsByTagName("t") as $t) {
        $v .= $t->textContent;
    }
    return $v;
}
function sheetXlsx(string $file): Generator
{
    if (!class_exists("ZipArchive") || !class_exists("XMLReader") || !class_exists("DOMDocument")) {
        throw new RuntimeException("Для чтения XLSX нужны PHP ZIP, XMLReader и DOM.");
    }
    $zip = new ZipArchive();
    if ($zip->open($file) !== true) {
        throw new RuntimeException("Не удалось открыть XLSX.");
    }
    try {
        $names = [];
        for ($i = 0; $i < $zip->numFiles; $i++) {
            $path = $zip->getNameIndex($i);
            if (preg_match('~^xl/worksheets/[^/]+\.xml$~i', $path)) {
                $names[] = $path;
            }
        }
        if (count($names) !== 1) {
            throw new RuntimeException("Оставьте в книге XLSX один лист с товарами.");
        }
        $shared = [];
        if ($zip->locateName("xl/sharedStrings.xml") !== false) {
            foreach (sheetXml($zip, "xl/sharedStrings.xml", "si") as $node) {
                if (count($shared) >= 40000) {
                    throw new RuntimeException("Слишком много строк в XLSX.");
                }
                $shared[] = sheetString($node);
            }
        }
        foreach (sheetXml($zip, $names[0], "row") as $row) {
            $cells = [];
            foreach ($row->getElementsByTagName("c") as $cell) {
                if (!preg_match('/^([A-X])[0-9]+$/D', $cell->getAttribute("r"), $m)) {
                    throw new RuntimeException("Поддерживается до 24 столбцов A–X.");
                }
                $k = ord($m[1]) - 65;
                if (isset($cells[$k]) || $cell->getElementsByTagName("f")->length) {
                    throw new RuntimeException(
                        "Удалите формулы и повторяющиеся ячейки. Вставьте только значения.",
                    );
                }
                $v = $cell->getElementsByTagName("v")->item(0)?->textContent ?? "";
                $cells[$k] = match ($cell->getAttribute("t")) {
                    "inlineStr" => sheetString($cell),
                    "s" => $shared[$v] ?? throw new RuntimeException("Ошибка словаря XLSX."),
                    "", "n", "str", "b" => $v,
                    default => throw new RuntimeException("Неподдерживаемый тип ячейки XLSX."),
                };
            }
            if ($cells) {
                yield array_replace(array_fill(0, max(array_keys($cells)) + 1, ""), $cells);
            }
        }
    } finally {
        $zip->close();
    }
}
function sheetCsv(string $file): Generator
{
    $f = fopen($file, "rb");
    if (fread($f, 3) !== "\xEF\xBB\xBF") {
        rewind($f);
    }
    $pos = ftell($f);
    $first = fgets($f);
    fseek($f, $pos);
    $sep = ";";
    $max = 0;
    foreach ([";", ",", "\t"] as $d) {
        $n = count(str_getcsv((string) $first, $d, '"', ""));
        if ($n > $max) {
            $max = $n;
            $sep = $d;
        }
    }
    $quoted=false;
    while(($line=fgets($f))!==false){
        if(substr_count($line,'"')%2)$quoted=!$quoted;
    }
    if($quoted)throw new RuntimeException('В CSV есть незакрытые кавычки.');
    fseek($f,$pos);
    while (($row = fgetcsv($f, 0, $sep, '"', "")) !== false) {
        foreach ($row as &$v) {
            $v = (string) $v;
            if (str_starts_with($v, "'") && sheetCsvCell(substr($v, 1)) === $v) {
                $v = substr($v, 1);
            }
        }
        unset($v);
        yield $row;
    }
    fclose($f);
}
function sheetRead(): array
{
    $f = $_FILES["table"] ?? [];
    if (($f["error"] ?? 1) !== 0 || !is_uploaded_file($f["tmp_name"]) || $f["size"] > 1900000) {
        throw new RuntimeException("Выберите CSV или XLSX до 1,9 МБ.");
    }
    $rows = [];
    $bytes = 0;
    $source = match (strtolower(pathinfo($f["name"], PATHINFO_EXTENSION))) {
        "xlsx" => sheetXlsx($f["tmp_name"]),
        "csv" => sheetCsv($f["tmp_name"]),
        default => throw new RuntimeException("Выберите CSV или XLSX."),
    };
    foreach ($source as $row) {
        if (count($row) > 24 || count($rows) > 1500) {
            throw new RuntimeException("Лимит импорта — 1500 записей и 24 столбца.");
        }
        foreach ($row as $v) {
            if (!preg_match("//u", $v) || str_contains($v, "\0")) {
                throw new RuntimeException("Сохраните таблицу в UTF-8.");
            }
        }
        if (!array_filter($row, "strlen")) {
            continue;
        }
        if (($bytes += strlen(j($row))) > 1750000) {
            throw new RuntimeException("Разделите таблицу на части до 1,75 МБ данных.");
        }
        if ($rows && count($row) > count($rows[0])) {
            throw new RuntimeException("Есть данные без заголовков.");
        }
        $rows[] = $row;
    }
    if (count($rows) < 2) {
        throw new RuntimeException("Нужны заголовки и хотя бы одна запись.");
    }
    return ["headers" => array_shift($rows), "rows" => $rows];
}
