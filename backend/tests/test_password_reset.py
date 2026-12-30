"""Tests for change-password and email OTP password reset flows."""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import PasswordResetOTP


def _register_and_login(client: TestClient, email: str, password: str = "StrongPass1!") -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Reset Tester",
            "email": email,
            "password": password,
            "confirm_password": password,
        },
    )
    assert reg.status_code == 201, reg.text
    login = client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": password},
    )
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_change_password_success_and_login(client: TestClient) -> None:
    email = "changepw@example.com"
    headers = _register_and_login(client, email, "OldPassword1!")

    # Reject wrong current password
    bad = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={
            "current_password": "WrongPassword1!",
            "new_password": "NewPassword2@",
            "confirm_password": "NewPassword2@",
        },
    )
    assert bad.status_code == 401

    # Reject identical password
    same = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={
            "current_password": "OldPassword1!",
            "new_password": "OldPassword1!",
            "confirm_password": "OldPassword1!",
        },
    )
    assert same.status_code == 422

    # Succeed with valid change
    ok = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={
            "current_password": "OldPassword1!",
            "new_password": "NewPassword2@",
            "confirm_password": "NewPassword2@",
        },
    )
    assert ok.status_code == 200

    # Old password fails; new password works
    old_login = client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": "OldPassword1!"},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": "NewPassword2@"},
    )
    assert new_login.status_code == 200


def test_forgot_password_otp_full_flow_and_protections(
    client: TestClient,
    db_session: Session,
) -> None:
    email = "forgototp@example.com"
    _register_and_login(client, email, "InitialPass1!")

    captured: dict[str, str] = {}

    def fake_send(*, recipient_email: str, recipient_name: str, otp_code: str, expires_minutes: int) -> None:
        captured["email"] = recipient_email
        captured["otp"] = otp_code

    with patch("app.services.auth_service.send_password_reset_otp_email", side_effect=fake_send):
        # Unknown email returns generic 200 without sending email
        unknown = client.post("/api/v1/auth/forgot-password", json={"email": "nobody@example.com"})
        assert unknown.status_code == 200
        assert "email" not in captured

        # Registered email sends 6-digit OTP
        resp = client.post("/api/v1/auth/forgot-password", json={"email": email})
        assert resp.status_code == 200
        assert captured["email"] == email
        assert len(captured["otp"]) == 6 and captured["otp"].isdigit()

        # Cooldown blocks immediate resend
        cooldown = client.post("/api/v1/auth/forgot-password", json={"email": email})
        assert cooldown.status_code == 429

    # Verify DB stores only a hash, never plaintext OTP
    otp_row = db_session.execute(
        select(PasswordResetOTP).where(PasswordResetOTP.email == email)
    ).scalar_one()
    assert otp_row.otp_hash != captured["otp"]
    assert len(otp_row.otp_hash) == 64

    # Wrong OTP decrements remaining attempts
    wrong = client.post(
        "/api/v1/auth/reset-password",
        json={
            "email": email,
            "otp": "000000" if captured["otp"] != "000000" else "999999",
            "new_password": "ResetPassword9#",
            "confirm_password": "ResetPassword9#",
        },
    )
    assert wrong.status_code == 400
    db_session.refresh(otp_row)
    assert otp_row.attempts == 1

    # Valid OTP resets password and marks OTP used
    ok = client.post(
        "/api/v1/auth/reset-password",
        json={
            "email": email,
            "otp": captured["otp"],
            "new_password": "ResetPassword9#",
            "confirm_password": "ResetPassword9#",
        },
    )
    assert ok.status_code == 200

    # Replay fails
    replay = client.post(
        "/api/v1/auth/reset-password",
        json={
            "email": email,
            "otp": captured["otp"],
            "new_password": "AnotherPassword8!",
            "confirm_password": "AnotherPassword8!",
        },
    )
    assert replay.status_code == 400

    # Old password fails; new password logs in
    assert client.post("/api/v1/auth/login", data={"username": email, "password": "InitialPass1!"}).status_code == 401
    assert client.post("/api/v1/auth/login", data={"username": email, "password": "ResetPassword9#"}).status_code == 200


def test_expired_otp_rejected(client: TestClient, db_session: Session) -> None:
    email = "expiredotp@example.com"
    _register_and_login(client, email, "InitialPass1!")
    captured: dict[str, str] = {}

    def fake_send(*, recipient_email: str, recipient_name: str, otp_code: str, expires_minutes: int) -> None:
        captured["otp"] = otp_code

    with patch("app.services.auth_service.send_password_reset_otp_email", side_effect=fake_send):
        assert client.post("/api/v1/auth/forgot-password", json={"email": email}).status_code == 200

    otp_row = db_session.execute(
        select(PasswordResetOTP).where(PasswordResetOTP.email == email)
    ).scalar_one()
    otp_row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.commit()

    resp = client.post(
        "/api/v1/auth/reset-password",
        json={
            "email": email,
            "otp": captured["otp"],
            "new_password": "ResetPassword9#",
            "confirm_password": "ResetPassword9#",
        },
    )
    assert resp.status_code == 400
    assert "expired" in resp.json()["message"].lower()
