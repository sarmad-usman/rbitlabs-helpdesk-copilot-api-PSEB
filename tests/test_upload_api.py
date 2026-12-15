"""Document upload endpoint: valid uploads, access control, and invalid uploads."""
import pytest

from app.config import settings

MB = 1024 * 1024
PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"


def file_part(name, data, content_type="text/plain"):
    return {"file": (name, data, content_type)}


def stored_files(upload_dir):
    return list(upload_dir.iterdir()) if upload_dir.exists() else []


def assert_rejected(response, status):
    assert response.status_code == status
    error = response.json()["error"]
    assert error["status"] == status
    assert error["request_id"]


# ---- happy path ------------------------------------------------------------

def test_editor_can_upload_a_text_document(client, headers_for, upload_dir):
    headers = headers_for("editor")
    response = client.post("/v1/documents", headers=headers,
                           files=file_part("vpn.txt", b"VPN access is reset from the self service portal."))
    assert response.status_code == 201
    assert response.json()["filename"] == "vpn.txt"
    assert response.json()["uploaded_by"] == "editor"

    saved = stored_files(upload_dir)
    assert len(saved) == 1
    assert saved[0].name != "vpn.txt"          # stored under a random server side name
    assert saved[0].suffix == ".txt"

    listed = client.get("/v1/documents", headers=headers).json()
    assert [d["filename"] for d in listed] == ["vpn.txt"]


def test_valid_pdf_is_accepted(client, headers_for):
    response = client.post("/v1/documents", headers=headers_for("admin"),
                           files=file_part("manual.pdf", PDF_BYTES, "application/pdf"))
    assert response.status_code == 201


# ---- access control --------------------------------------------------------

def test_reader_cannot_upload(client, headers_for, upload_dir):
    response = client.post("/v1/documents", headers=headers_for("reader"), files=file_part("a.txt", b"hello"))
    assert_rejected(response, 403)
    assert stored_files(upload_dir) == []


def test_upload_without_token_is_rejected(client):
    response = client.post("/v1/documents", headers={"X-API-Key": "orbit-dev-key"}, files=file_part("a.txt", b"hello"))
    assert_rejected(response, 401)


def test_upload_without_api_key_is_rejected(client):
    assert_rejected(client.post("/v1/documents", files=file_part("a.txt", b"hello")), 401)


# ---- invalid uploads: nothing may be stored --------------------------------

@pytest.mark.parametrize("name,data,ctype,status", [
    ("setup.exe", b"MZ\x90\x00", "application/octet-stream", 415),   # extension not allowed
    ("photo.png", b"\x89PNG\r\n\x1a\n", "image/png", 415),            # extension not allowed
    ("notes.txt", b"hello", "image/png", 415),                         # content type does not match extension
    ("fake.pdf", b"plain text pretending to be a pdf", "application/pdf", 415),   # spoofed PDF
    ("renamed.txt", b"MZ\x90\x00\x03\x00\x00\x00", "text/plain", 415),            # binary renamed to .txt
    ("empty.txt", b"", "text/plain", 400),                              # empty file
    ("blank.md", b"  \n\n ", "text/markdown", 400),                    # whitespace only
    ("latin1.txt", b"caf\xe9 \xff\xfe\xfa", "text/plain", 400),        # not UTF-8
])
def test_invalid_uploads_are_rejected_and_not_stored(client, headers_for, upload_dir, name, data, ctype, status):
    headers = headers_for("editor")
    response = client.post("/v1/documents", headers=headers, files=file_part(name, data, ctype))
    assert_rejected(response, status)
    assert stored_files(upload_dir) == []
    assert client.get("/v1/documents", headers=headers).json() == []


def test_oversize_upload_gets_413(client, headers_for, upload_dir, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    headers = headers_for("editor")
    response = client.post("/v1/documents", headers=headers, files=file_part("big.txt", b"a" * (MB + 1)))
    assert_rejected(response, 413)
    assert stored_files(upload_dir) == []


def test_file_exactly_at_the_limit_is_accepted(client, headers_for, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    response = client.post("/v1/documents", headers=headers_for("editor"), files=file_part("edge.txt", b"a" * MB))
    assert response.status_code == 201


def test_missing_file_field_gets_422(client, headers_for):
    response = client.post("/v1/documents", headers=headers_for("editor"))
    assert_rejected(response, 422)


def test_path_traversal_in_filename_is_neutralised(client, headers_for, upload_dir):
    response = client.post("/v1/documents", headers=headers_for("editor"),
                           files=file_part("../../evil.txt", b"harmless text"))
    assert response.status_code == 201
    assert response.json()["filename"] == "evil.txt"             # directories removed
    saved = stored_files(upload_dir)
    assert len(saved) == 1 and saved[0].name != "evil.txt"       # random name, inside the upload folder
    assert not (upload_dir.parent / "evil.txt").exists()
    assert not (upload_dir.parent.parent / "evil.txt").exists()
