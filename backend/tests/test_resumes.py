"""Resume upload, listing, ownership, and deletion tests."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from tests.conftest import (
    make_valid_docx_bytes,
    make_valid_pdf_bytes,
    register_and_login,
)


def test_upload_valid_pdf(
    client: TestClient,
    test_env: tuple[Settings, Path],
) -> None:
    _, storage_dir = test_env
    _, token = register_and_login(client, email="pdfuser@example.com")
    response = client.post(
        "/api/v1/resumes/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("my_resume.pdf", make_valid_pdf_bytes(), "application/pdf")},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["original_filename"] == "my_resume.pdf"
    assert data["file_type"] == "pdf"
    assert data["file_size"] > 0
    assert data["upload_status"] == "uploaded"
    assert "file_path" not in data
    assert "stored_filename" not in data

    saved_files = [p for p in storage_dir.iterdir() if p.is_file()]
    assert len(saved_files) == 1
    assert saved_files[0].suffix == ".pdf"


def test_upload_valid_docx(
    client: TestClient,
    test_env: tuple[Settings, Path],
) -> None:
    _, storage_dir = test_env
    _, token = register_and_login(client, email="docxuser@example.com")
    response = client.post(
        "/api/v1/resumes/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={
            "file": (
                "resume.docx",
                make_valid_docx_bytes(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["original_filename"] == "resume.docx"
    assert data["file_type"] == "docx"
    saved_files = [p for p in storage_dir.iterdir() if p.is_file()]
    assert len(saved_files) == 1
    assert saved_files[0].suffix == ".docx"


def test_upload_invalid_extension_and_spoofed_pdf(client: TestClient) -> None:
    _, token = register_and_login(client, email="invalid@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    txt_resp = client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )
    assert txt_resp.status_code == 400

    # Client lies about MIME type and extension, but actual bytes are not a PDF.
    spoofed_resp = client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("fake.pdf", b"not actually a pdf file", "application/pdf")},
    )
    assert spoofed_resp.status_code == 400


def test_upload_exceeds_size_limit(client: TestClient) -> None:
    _, token = register_and_login(client, email="bigfile@example.com")
    oversized = b"%PDF-1.4\n" + (b"A" * (5 * 1024 * 1024 + 10))
    response = client.post(
        "/api/v1/resumes/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("huge.pdf", oversized, "application/pdf")},
    )
    assert response.status_code == 413


def test_list_own_resumes_and_prevent_cross_user_access(client: TestClient) -> None:
    _, token_a = register_and_login(client, email="usera@example.com")
    _, token_b = register_and_login(client, email="userb@example.com")

    upload_a = client.post(
        "/api/v1/resumes/upload",
        headers={"Authorization": f"Bearer {token_a}"},
        files={"file": ("a.pdf", make_valid_pdf_bytes("A"), "application/pdf")},
    )
    assert upload_a.status_code == 201
    resume_a_id = upload_a.json()["id"]

    # User A sees their resume.
    list_a = client.get(
        "/api/v1/resumes/",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert list_a.status_code == 200
    assert [r["id"] for r in list_a.json()] == [resume_a_id]

    # User B sees empty list and cannot view or delete User A's resume.
    list_b = client.get(
        "/api/v1/resumes/",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert list_b.status_code == 200
    assert list_b.json() == []

    get_b = client.get(
        f"/api/v1/resumes/{resume_a_id}",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert get_b.status_code == 404

    del_b = client.delete(
        f"/api/v1/resumes/{resume_a_id}",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert del_b.status_code == 404


def test_delete_resume_removes_record_and_file(
    client: TestClient,
    test_env: tuple[Settings, Path],
) -> None:
    _, storage_dir = test_env
    _, token = register_and_login(client, email="del@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    upload = client.post(
        "/api/v1/resumes/upload",
        headers=headers,
        files={"file": ("delete_me.pdf", make_valid_pdf_bytes(), "application/pdf")},
    )
    assert upload.status_code == 201
    resume_id = upload.json()["id"]
    assert len([p for p in storage_dir.iterdir() if p.is_file()]) == 1

    del_resp = client.delete(f"/api/v1/resumes/{resume_id}", headers=headers)
    assert del_resp.status_code == 200
    assert del_resp.json()["status"] == "success"

    # Record and physical file should both be gone.
    get_resp = client.get(f"/api/v1/resumes/{resume_id}", headers=headers)
    assert get_resp.status_code == 404
    assert [p for p in storage_dir.iterdir() if p.is_file()] == []
