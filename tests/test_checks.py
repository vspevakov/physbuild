from io import BytesIO
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

import pytest

from analysis_service.checks import MAX_ENTRIES, MAX_UNPACKED, check


def make_zip(files, compression=ZIP_DEFLATED):
    buffer = BytesIO()
    with ZipFile(buffer, "w", compression=compression) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


@pytest.mark.parametrize(
    ("filename", "content", "expected"),
    [
        ("hello.PY", b"pass", True),
        ("empty.py", b"", False),
        ("main.cpp", b" \n\t", False),
        ("README.md", b"hello", False),
        ("bad.zip", b"not a zip", False),
        ("empty.zip", make_zip({}), False),
        ("folder.zip", make_zip({"src/": b""}), False),
        ("readme.zip", make_zip({"README.md": b"pass", "a.py": b" "}), False),
        ("mac.zip", make_zip({"__MACOSX/._main.py": b"meta"}), True),
        ("project.ZIP", make_zip({"src/main.py": b"print(123)"}), True),
        ("project.zip", make_zip({"README": b"hi", "a.java": b"class A{}"}, ZIP_STORED), True),
    ],
)
def test_check(filename, content, expected):
    result = check(filename, content)
    assert result.success is expected
    assert result.details


def test_corrupt_content_after_valid_source():
    data = make_zip({"main.py": b"pass", "info.txt": b"hello"}, ZIP_STORED)
    assert not check("broken.zip", data.replace(b"hello", b"oops!")).success


def test_zip_limits():
    files = {f"{i}.py": b"x" for i in range(MAX_ENTRIES + 1)}
    assert not check("many.zip", make_zip(files)).success
    content = make_zip({"large.py": b"x" * (MAX_UNPACKED + 1)})
    assert not check("large.zip", content).success
