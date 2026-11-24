"""Counsellor guidance-note validation and optimistic-concurrency tests."""

from __future__ import annotations

import pytest

from app.extensions import db
from app.models import GuidanceNote, User
from app.seeds.seed_careers import seed_careers
from app.tests.test_privileged import create_privileged, create_student, login, setup_institution

PASSWORD = "StrongPass1!"


@pytest.fixture()
def seeded_client(client):
    seed_careers()
    return client


@pytest.fixture()
def counsellor_client(seeded_client, app):
    create_privileged(app, "admin", "admin@example.com")
    create_privileged(app, "counsellor", "ravi@example.com")
    student_profile_id = create_student(seeded_client, app)
    setup_institution(
        app,
        "admin@example.com",
        counsellor_emails=["ravi@example.com"],
        student_emails=["student@example.com"],
    )

    seeded_client.post("/api/auth/logout")
    login(seeded_client, "admin@example.com")
    counsellor_id = User.query.filter_by(email="ravi@example.com").one().counsellor_profile.id
    assigned = seeded_client.post(
        "/api/admin/assignments",
        json={
            "student_profile_id": student_profile_id,
            "counsellor_profile_id": counsellor_id,
        },
    )
    assert assigned.status_code == 201

    seeded_client.post("/api/auth/logout")
    login(seeded_client, "ravi@example.com")
    return seeded_client, student_profile_id


def add_note(client, profile_id: int, text: str = "Initial guidance"):
    response = client.post(
        f"/api/counsellor/students/{profile_id}/notes", json={"note": text}
    )
    assert response.status_code == 201
    return response.get_json()["note"]


def test_note_versions_start_at_zero_and_appear_in_detail(counsellor_client):
    client, profile_id = counsellor_client
    note = add_note(client, profile_id)
    assert note["version"] == 0

    detail = client.get(f"/api/counsellor/students/{profile_id}")
    assert detail.status_code == 200
    assert detail.get_json()["guidance_notes"][0]["version"] == 0


def test_stale_note_update_returns_conflict_and_fresh_version_succeeds(counsellor_client):
    client, profile_id = counsellor_client
    note = add_note(client, profile_id)
    note_id = note["id"]

    first = client.patch(
        f"/api/counsellor/notes/{note_id}",
        json={"note": "First accepted change", "expected_version": 0},
    )
    assert first.status_code == 200
    assert first.get_json()["note"]["version"] == 1

    stale = client.patch(
        f"/api/counsellor/notes/{note_id}",
        json={"note": "Stale overwrite", "expected_version": 0},
    )
    assert stale.status_code == 409
    assert stale.get_json()["error"]["code"] == "note_version_conflict"

    saved = db.session.get(GuidanceNote, note_id)
    assert saved.note == "First accepted change"
    assert saved.version == 1

    fresh = client.patch(
        f"/api/counsellor/notes/{note_id}",
        json={"note": "Second accepted change", "expected_version": 1},
    )
    assert fresh.status_code == 200
    assert fresh.get_json()["note"]["version"] == 2
    db.session.expire_all()
    assert db.session.get(GuidanceNote, note_id).note == "Second accepted change"


def test_stale_note_delete_returns_conflict_and_fresh_version_deletes(counsellor_client):
    client, profile_id = counsellor_client
    note = add_note(client, profile_id, "Delete me")
    note_id = note["id"]

    stale = client.delete(
        f"/api/counsellor/notes/{note_id}", json={"expected_version": 99}
    )
    assert stale.status_code == 409
    assert stale.get_json()["error"]["code"] == "note_version_conflict"
    assert db.session.get(GuidanceNote, note_id) is not None

    fresh = client.delete(
        f"/api/counsellor/notes/{note_id}", json={"expected_version": 0}
    )
    assert fresh.status_code == 200
    assert db.session.get(GuidanceNote, note_id) is None


def test_note_validation_and_backward_compatible_update(counsellor_client):
    client, profile_id = counsellor_client
    note = add_note(client, profile_id)
    note_id = note["id"]

    bad_text = client.patch(f"/api/counsellor/notes/{note_id}", json={"note": 42})
    assert bad_text.status_code == 400
    empty = client.patch(f"/api/counsellor/notes/{note_id}", json={"note": "   "})
    assert empty.status_code == 400
    too_long = client.patch(f"/api/counsellor/notes/{note_id}", json={"note": "x" * 3001})
    assert too_long.status_code == 400
    bad_version = client.patch(
        f"/api/counsellor/notes/{note_id}",
        json={"note": "Valid", "expected_version": "one"},
    )
    assert bad_version.status_code == 400

    # Older clients that do not send expected_version still work and increment
    # the version so any later stale client is rejected.
    legacy = client.patch(f"/api/counsellor/notes/{note_id}", json={"note": "Legacy client"})
    assert legacy.status_code == 200
    assert legacy.get_json()["note"]["version"] == 1


def test_another_counsellor_cannot_update_or_delete_note(seeded_client, app):
    create_privileged(app, "admin", "admin@example.com")
    create_privileged(app, "counsellor", "owner@example.com")
    create_privileged(app, "counsellor", "other@example.com")
    profile_id = create_student(seeded_client, app)
    setup_institution(
        app,
        "admin@example.com",
        counsellor_emails=["owner@example.com", "other@example.com"],
        student_emails=["student@example.com"],
    )
    owner_id = User.query.filter_by(email="owner@example.com").one().counsellor_profile.id

    seeded_client.post("/api/auth/logout")
    login(seeded_client, "admin@example.com")
    assert seeded_client.post(
        "/api/admin/assignments",
        json={"student_profile_id": profile_id, "counsellor_profile_id": owner_id},
    ).status_code == 201

    seeded_client.post("/api/auth/logout")
    login(seeded_client, "owner@example.com")
    note = add_note(seeded_client, profile_id)
    seeded_client.post("/api/auth/logout")

    login(seeded_client, "other@example.com")
    blocked_patch = seeded_client.patch(
        f"/api/counsellor/notes/{note['id']}", json={"note": "Not mine"}
    )
    blocked_delete = seeded_client.delete(f"/api/counsellor/notes/{note['id']}")
    assert blocked_patch.status_code == 404
    assert blocked_delete.status_code == 404
    assert db.session.get(GuidanceNote, note["id"]) is not None
