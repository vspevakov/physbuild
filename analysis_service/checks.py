from dataclasses import dataclass
from io import BytesIO
from pathlib import PurePosixPath
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile, ZipInfo
from zlib import error as ZlibError

SOURCE_SUFFIXES = {".py", ".java", ".cs", ".go", ".c", ".cpp", ".js", ".ts", ".kt", ".rs"}
MAX_ENTRIES = 1000
MAX_UNPACKED = 50 * 1024 * 1024


@dataclass(frozen=True)
class CheckResult:
    success: bool
    details: str


def check_source(filename: str, content: bytes) -> CheckResult:
    if PurePosixPath(filename).suffix.lower() not in SOURCE_SUFFIXES:
        return CheckResult(False, "Неподдерживаемое расширение исходного файла")
    if not content.strip():
        return CheckResult(False, "Исходный файл пуст")
    return CheckResult(True, "Найден непустой исходный файл")


def zip_limit_error(entries: list[ZipInfo]) -> str | None:
    # Сверяет число записей и их суммарный размер с лимитами.
    if len(entries) > MAX_ENTRIES:
        return "В ZIP больше 1000 записей"
    if sum(item.file_size for item in entries) > MAX_UNPACKED:
        return "Содержимое ZIP превышает 50 МиБ"
    return None


def is_supported_zip_entry(item: ZipInfo) -> bool:
    # Проверяет флаг шифрования и способ сжатия файла.
    encrypted = bool(item.flag_bits & 1)
    return not encrypted and item.compress_type in {ZIP_STORED, ZIP_DEFLATED}


def check_zip_entries(archive: ZipFile, entries: list[ZipInfo]) -> CheckResult:
    # Ищет в архиве хотя бы один подходящий исходник.
    found_source = False
    for item in entries:
        if item.is_dir():
            continue
        if not is_supported_zip_entry(item):
            return CheckResult(False, "ZIP зашифрован или использует неподдерживаемое сжатие")
        content = archive.read(item)
        if check_source(item.filename, content).success:
            found_source = True

    if found_source:
        return CheckResult(True, "В ZIP найдены непустые исходники")
    return CheckResult(False, "В ZIP нет непустых исходников")


def check_zip(filename: str, content: bytes) -> CheckResult:
    # Открывает ZIP в памяти и проверяет лимиты перед чтением файлов.
    try:
        with ZipFile(BytesIO(content)) as archive:
            entries = archive.infolist()
            error = zip_limit_error(entries)
            if error:
                return CheckResult(False, error)
            return check_zip_entries(archive, entries)
    except (BadZipFile, ZlibError, EOFError, ValueError, NotImplementedError, OSError):
        return CheckResult(False, "ZIP повреждён или имеет неподдерживаемый формат")


def check(filename: str, content: bytes) -> CheckResult:
    strategy = check_zip if filename.lower().endswith(".zip") else check_source
    return strategy(filename, content)
