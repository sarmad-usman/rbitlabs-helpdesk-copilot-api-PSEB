"""Invalid and unsafe upload cases (no web framework needed).

Each rejected case asserts the exact HTTP status the API will return.
"""
import pytest

from app.uploads import MAX_FILENAME_LENGTH, UploadRejected, clean_filename, validate_upload

MB = 1024 * 1024
PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"


def reject(filename, content_type, data, max_bytes=MB):
    with pytest.raises(UploadRejected) as info:
        validate_upload(filename, content_type, data, max_bytes)
    return info.value


# ---- valid files -----------------------------------------------------------

@pytest.mark.parametrize("name,ctype,data", [
    ("vpn.txt", "text/plain", b"Reset the VPN token in the portal."),
    ("guide.md", "text/markdown", b"# Guide\nUse the portal."),
    ("guide.md", "text/plain", b"# Guide"),
    ("UPPER.TXT", "text/plain; charset=utf-8", b"upper case extension"),
    ("manual.pdf", "application/pdf", PDF_BYTES),
    ("noctype.txt", None, b"browser sent no content type"),
    ("octet.txt", "application/octet-stream", b"generic type is tolerated"),
    ("bom.txt", "text/plain", "\ufeffUTF-8 with BOM".encode("utf-8")),
])
def test_valid_files_are_accepted(name, ctype, data):
    result = validate_upload(name, ctype, data, MB)
    assert result.original_name == name
    assert result.content


def test_file_exactly_at_the_limit_is_accepted():
    assert validate_upload("edge.txt", "text/plain", b"a" * MB, MB).content


# ---- wrong extension -------------------------------------------------------

@pytest.mark.parametrize("name", ["setup.exe", "photo.png", "script.py", "page.html", "archive.zip",
                                  "noextension", ".txt", "trailingdot.", "report.txt.exe"])
def test_disallowed_extensions_get_415(name):
    assert reject(name, "text/plain", b"hello").status_code == 415


# ---- declared content type does not match ----------------------------------

@pytest.mark.parametrize("name,ctype", [
    ("notes.txt", "image/png"),
    ("notes.md", "application/x-msdownload"),
    ("manual.pdf", "text/html"),
    ("manual.pdf", "text/plain"),
])
def test_mismatched_content_type_gets_415(name, ctype):
    assert reject(name, ctype, PDF_BYTES if name.endswith(".pdf") else b"hello").status_code == 415


# ---- size ------------------------------------------------------------------

def test_oversize_file_gets_413():
    err = reject("big.txt", "text/plain", b"a" * (MB + 1))
    assert err.status_code == 413


def test_empty_file_gets_400():
    assert reject("empty.txt", "text/plain", b"").status_code == 400


@pytest.mark.parametrize("data", [b"   ", b"\n\n\t\n"])
def test_whitespace_only_text_gets_400(data):
    assert reject("blank.txt", "text/plain", data).status_code == 400


# ---- spoofed content (extension says one thing, bytes say another) ---------

def test_text_file_renamed_to_pdf_gets_415():
    err = reject("fake.pdf", "application/pdf", b"this is plain text, not a pdf")
    assert err.status_code == 415
    assert "PDF" in err.detail


@pytest.mark.parametrize("payload", [
    b"MZ\x90\x00\x03\x00\x00\x00",            # Windows executable header
    b"\x7fELF\x02\x01\x01\x00",                # Linux executable header
    b"PK\x03\x04\x14\x00\x00\x00",             # zip archive
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR",    # PNG image
])
def test_binary_file_renamed_to_txt_gets_415(payload):
    assert reject("harmless.txt", "text/plain", payload).status_code == 415
    assert reject("harmless.md", "text/markdown", payload).status_code == 415


def test_non_utf8_text_gets_400():
    assert reject("latin1.txt", "text/plain", b"caf\xe9 \xff\xfe\xfa").status_code == 400


# ---- unsafe file names -----------------------------------------------------

@pytest.mark.parametrize("raw,expected", [
    ("../../etc/passwd.txt", "passwd.txt"),
    ("..\\..\\windows\\evil.md", "evil.md"),
    ("C:\\Users\\sarmad\\notes.txt", "notes.txt"),
    ("/absolute/path/readme.md", "readme.md"),
    ("no\nte\rs.txt", "notes.txt"),
])
def test_directory_parts_and_control_characters_are_removed(raw, expected):
    assert clean_filename(raw) == expected


@pytest.mark.parametrize("raw", [None, "", "   ", "..", ".", "a\x00.txt", "folder/"])
def test_missing_or_dangerous_names_get_400(raw):
    with pytest.raises(UploadRejected) as info:
        clean_filename(raw)
    assert info.value.status_code == 400


def test_very_long_names_are_shortened_but_keep_their_extension():
    name = clean_filename("a" * 400 + ".txt")
    assert len(name) <= MAX_FILENAME_LENGTH
    assert name.endswith(".txt")


def test_validation_uses_the_cleaned_name():
    result = validate_upload("../../secret/notes.txt", "text/plain", b"hello", MB)
    assert result.original_name == "notes.txt"
