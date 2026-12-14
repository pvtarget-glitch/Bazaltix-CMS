<?php
declare(strict_types=1);

// An anonymous cache hit only needs the hosting guard and storage access.
const ROOT = __DIR__;
const VERSION = '2.13.6';
require_once ROOT.'/security.php';
require_once ROOT.'/storage.php';
require_once ROOT.'/performance.php';
require_once ROOT."/domain/responsive.php";
