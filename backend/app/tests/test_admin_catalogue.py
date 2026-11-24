"""Admin catalogue CRUD, validation and database-verification tests."""

from __future__ import annotations

import pytest

from app.extensions import db
from app.models import (
    Career,
    CareerRequiredSkill,
    Course,
    EducationPathway,
    LearningResource,
    Skill,
    User,
)
from app.seeds.seed_careers import seed_careers

PASSWORD = "StrongPass1!"


@pytest.fixture()
def seeded_client(client):
    seed_careers()
    return client


def create_admin(app, email="catalogue-admin@example.com"):
    user = User(
        full_name="Catalogue Admin",
        email=email,
        role="admin",
        is_email_verified=True,
        is_active=True,
        consent_data_collection=True,
    )
    user.set_password(PASSWORD)
    db.session.add(user)
    db.session.commit()
    return user


def login(client, email="catalogue-admin@example.com"):
    response = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200


@pytest.fixture()
def admin_client(seeded_client, app):
    create_admin(app)
    login(seeded_client)
    return seeded_client


def created_id(response, key: str) -> int:
    assert response.status_code == 201, response.get_json()
    return response.get_json()[key]["id"]


def test_admin_creates_updates_and_deletes_pathway(admin_client, app):
    created = admin_client.post(
        "/api/admin/pathways",
        json={
            "name": "Custom Science Bridge",
            "category": "PUC / Higher Secondary",
            "description": "Admin-managed route",
            "typical_duration": "2 years",
            "eligibility": "Class 10 with science subjects",
            "state_applicability": "Karnataka, Kerala",
            "verification_status": "verified",
            "source_reference": "https://example.edu/science-bridge",
        },
    )
    pathway_id = created_id(created, "pathway")
    pathway = db.session.get(EducationPathway, pathway_id)
    assert pathway.name == "Custom Science Bridge"
    assert pathway.eligibility == "Class 10 with science subjects"
    assert pathway.state_applicability == ["Karnataka", "Kerala"]
    assert pathway.verification_status == "verified"
    assert pathway.source_reference == "https://example.edu/science-bridge"

    duplicate = admin_client.post(
        "/api/admin/pathways",
        json={"name": "custom science bridge", "category": "PUC / Higher Secondary"},
    )
    assert duplicate.status_code == 409
    assert duplicate.get_json()["error"]["code"] == "duplicate"

    unverified = admin_client.patch(
        f"/api/admin/pathways/{pathway_id}",
        json={"verification_status": "verified", "source_reference": "   "},
    )
    assert unverified.status_code == 400
    assert "source reference" in unverified.get_json()["error"]["message"].lower()

    updated = admin_client.patch(
        f"/api/admin/pathways/{pathway_id}",
        json={"eligibility": "Updated eligibility", "is_active": False, "name": "Custom Science Route"},
    )
    assert updated.status_code == 200
    assert updated.get_json()["pathway"]["name"] == "Custom Science Route"
    db.session.expire(pathway)
    assert pathway.eligibility == "Updated eligibility"
    assert pathway.is_active is False

    missing = admin_client.delete("/api/admin/pathways/99999")
    assert missing.status_code == 404
    assert admin_client.delete(f"/api/admin/pathways/{pathway_id}").status_code == 200
    assert db.session.get(EducationPathway, pathway_id) is None


def test_admin_creates_updates_and_deletes_career_with_eligibility(admin_client, app):
    pathway_id = created_id(
        admin_client.post(
            "/api/admin/pathways",
            json={"name": "Admin Career Pathway", "category": "Diploma"},
        ),
        "pathway",
    )
    bad_slug = admin_client.post(
        "/api/admin/careers",
        json={"name": "Bad Slug Career", "slug": "Bad Slug!", "category": "Engineering"},
    )
    assert bad_slug.status_code == 400
    assert "slug" in bad_slug.get_json()["error"]["message"]

    verified_without_source = admin_client.post(
        "/api/admin/careers",
        json={
            "name": "Unsourced Career",
            "slug": "unsourced-career",
            "category": "Engineering",
            "verification_status": "verified",
        },
    )
    assert verified_without_source.status_code == 400

    created = admin_client.post(
        "/api/admin/careers",
        json={
            "name": "Admin Test Career",
            "slug": "admin-test-career",
            "category": "Engineering",
            "education_pathway_id": pathway_id,
            "description": "A career created in the admin UI.",
            "eligibility": "Class 10 science",
            "related_interests": ["Computers and Technology", "Mathematics"],
            "related_strengths": ["Problem-solving", "Logical thinking"],
            "career_opportunities": ["Junior developer", "Software tester"],
            "duration": "2 years",
            "state_applicability": ["Karnataka", "All India"],
            "verification_status": "verified",
            "source_reference": "https://example.edu/career",
        },
    )
    career_id = created_id(created, "career")
    career = db.session.get(Career, career_id)
    assert career.education_pathway_id == pathway_id
    assert career.state_applicability == ["All India", "Karnataka"]
    assert career.last_updated is not None
    assert set(career.interest_names()) == {"Computers and Technology", "Mathematics"}
    assert set(career.strength_names()) == {"Problem-solving", "Logical thinking"}
    assert {item.title for item in career.opportunities} == {"Junior developer", "Software tester"}

    invalid_interest = admin_client.patch(
        f"/api/admin/careers/{career_id}",
        json={"related_interests": ["Not a questionnaire interest"]},
    )
    assert invalid_interest.status_code == 400
    assert invalid_interest.get_json()["error"]["code"] == "validation_error"

    updated_relations = admin_client.patch(
        f"/api/admin/careers/{career_id}",
        json={
            "related_interests": "Science, Mathematics",
            "related_strengths": ["Creativity"],
            "career_opportunities": "Data analyst",
        },
    )
    assert updated_relations.status_code == 200
    db.session.expire(career)
    assert set(career.interest_names()) == {"Science", "Mathematics"}
    assert career.strength_names() == ["Creativity"]
    assert [item.title for item in career.opportunities] == ["Data analyst"]

    duplicate = admin_client.post(
        "/api/admin/careers",
        json={"name": "Other", "slug": "admin-test-career", "category": "Engineering"},
    )
    assert duplicate.status_code == 409

    eligibility = admin_client.patch(
        f"/api/admin/careers/{career_id}/eligibility",
        json={
            "eligibility": "Class 12 science or diploma",
            "duration": "3 years",
            "state_applicability": "Tamil Nadu",
            "source_reference": "https://example.edu/updated-career",
        },
    )
    assert eligibility.status_code == 200
    db.session.expire(career)
    assert career.eligibility == "Class 12 science or diploma"
    assert career.duration == "3 years"
    assert career.state_applicability == ["Tamil Nadu"]
    assert career.source_reference == "https://example.edu/updated-career"

    unsupported = admin_client.patch(
        f"/api/admin/careers/{career_id}/eligibility", json={"name": "Not eligibility"}
    )
    assert unsupported.status_code == 400

    deactivated = admin_client.patch(f"/api/admin/careers/{career_id}", json={"is_active": False})
    assert deactivated.status_code == 200
    assert db.session.get(Career, career_id).is_active is False

    assert admin_client.delete(f"/api/admin/careers/{career_id}").status_code == 200
    assert db.session.get(Career, career_id) is None
    # The pathway now has no linked careers, so it can also be removed.
    assert admin_client.delete(f"/api/admin/pathways/{pathway_id}").status_code == 200


def test_admin_manages_skills_courses_and_learning_resources(admin_client, app):
    skill_id = created_id(admin_client.post("/api/admin/skills", json={"name": "Admin Test Skill"}), "skill")
    skill = db.session.get(Skill, skill_id)
    assert skill.name == "Admin Test Skill"

    duplicate_skill = admin_client.post("/api/admin/skills", json={"name": "admin test skill"})
    assert duplicate_skill.status_code == 409

    course_id = created_id(
        admin_client.post(
            "/api/admin/courses",
            json={
                "name": "Admin Test Course",
                "career_id": Career.query.filter_by(slug="software-developer").one().id,
                "category": "Certificate",
                "eligibility": "Class 10",
                "duration": "12 weeks",
                "state_applicability": "All India",
                "source_reference": "https://example.edu/course",
                "verification_status": "verified",
            },
        ),
        "course",
    )
    course = db.session.get(Course, course_id)
    assert course.eligibility == "Class 10"
    assert course.state_applicability == ["All India"]

    resource_id = created_id(
        admin_client.post(
            "/api/admin/learning-resources",
            json={
                "title": "Admin Test Resource",
                "provider": "Example",
                "url": "https://example.edu/resource",
                "resource_type": "course",
                "skill_id": skill_id,
                "career_id": Career.query.filter_by(slug="software-developer").one().id,
                "duration_hours": 12,
                "cost_type": "free",
                "verification_status": "verified",
                "source_reference": "https://example.edu/resource",
            },
        ),
        "resource",
    )
    resource = db.session.get(LearningResource, resource_id)
    assert resource.url == "https://example.edu/resource"
    assert resource.duration_hours == 12

    bad_url = admin_client.patch(
        f"/api/admin/learning-resources/{resource_id}", json={"url": "javascript:alert(1)"}
    )
    assert bad_url.status_code == 400
    bad_duration = admin_client.patch(
        f"/api/admin/learning-resources/{resource_id}", json={"duration_hours": -5}
    )
    assert bad_duration.status_code == 400

    updated_skill = admin_client.patch(f"/api/admin/skills/{skill_id}", json={"category": "Technical"})
    assert updated_skill.status_code == 200
    assert db.session.get(Skill, skill_id).category == "Technical"

    assert admin_client.delete(f"/api/admin/learning-resources/{resource_id}").status_code == 200
    assert admin_client.delete(f"/api/admin/courses/{course_id}").status_code == 200
    assert admin_client.delete(f"/api/admin/skills/{skill_id}").status_code == 200
    assert db.session.get(LearningResource, resource_id) is None
    assert db.session.get(Course, course_id) is None
    assert db.session.get(Skill, skill_id) is None


def test_admin_replaces_required_skills_and_guards_references(admin_client, app):
    career = Career.query.filter_by(slug="software-developer").one()
    existing_skill = Skill.query.filter_by(name="Programming").one()
    new_skill_name = "Admin Created Required Skill"

    response = admin_client.put(
        f"/api/admin/careers/{career.id}/required-skills",
        json={
            "required_skills": [
                {"skill_id": existing_skill.id, "importance": "core", "priority": 1},
                {"name": new_skill_name, "importance": "important", "priority": 2},
            ]
        },
    )
    assert response.status_code == 200
    links = CareerRequiredSkill.query.filter_by(career_id=career.id).order_by(CareerRequiredSkill.priority).all()
    assert len(links) == 2
    assert links[0].skill_id == existing_skill.id
    assert links[0].importance == "core"
    assert links[1].skill.name == new_skill_name
    assert links[1].importance == "important"

    duplicate = admin_client.put(
        f"/api/admin/careers/{career.id}/required-skills",
        json={"required_skills": [{"skill_id": existing_skill.id}, {"skill_id": existing_skill.id}]},
    )
    assert duplicate.status_code == 400

    bad_importance = admin_client.put(
        f"/api/admin/careers/{career.id}/required-skills",
        json={"required_skills": [{"skill_id": existing_skill.id, "importance": "critical"}]},
    )
    assert bad_importance.status_code == 400

    new_skill = Skill.query.filter_by(name=new_skill_name).one()
    in_use = admin_client.delete(f"/api/admin/skills/{new_skill.id}")
    assert in_use.status_code == 409
    assert in_use.get_json()["error"]["code"] == "catalogue_in_use"

    career_detail = admin_client.get(f"/api/careers/{career.slug}")
    assert [item["name"] for item in career_detail.get_json()["career"]["required_skills"]] == [
        "Programming",
        new_skill_name,
    ]

    # Removing the new link makes the skill deletable again.
    assert admin_client.put(
        f"/api/admin/careers/{career.id}/required-skills",
        json={"required_skills": [{"skill_id": existing_skill.id, "importance": "core", "priority": 1}]},
    ).status_code == 200
    assert admin_client.delete(f"/api/admin/skills/{new_skill.id}").status_code == 200


def test_catalogue_management_requires_admin_role(client, app):
    create_admin(app, "admin-only@example.com")
    from app.tests.test_privileged import create_student

    student_id = create_student(client, app, "catalogue-student@example.com")
    assert student_id
    for path in ("/api/admin/catalogue/options", "/api/admin/pathways", "/api/admin/courses"):
        assert client.get(path).status_code == 403
    assert client.post("/api/admin/skills", json={"name": "Blocked Skill"}).status_code == 403
