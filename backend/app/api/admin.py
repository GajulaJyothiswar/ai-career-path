"""Administration endpoints for accounts, assignments and catalogue upkeep."""

from __future__ import annotations

from datetime import date

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy import or_

from app.extensions import db
from app.ml.predict import model_status
from app.models import (
    ActivityLog,
    Career,
    CounsellorProfile,
    Course,
    EducationPathway,
    InstitutionMembership,
    LearningResource,
    Recommendation,
    Skill,
    SkillGapReport,
    StudentCounsellorAssignment,
    StudentProfile,
    StudentSchoolConsent,
    User,
)
from app.services import catalogue_service
from app.services.auth_service import find_user_by_email, log_activity
from app.services.tenant_service import (
    active_school_consent,
    current_membership,
    require_student_access,
    require_tenant,
)
from app.utils.errors import ApiError
from app.utils.validators import (
    as_bool,
    is_valid_email,
    normalise_email,
    require_fields,
    validate_password,
)
from .decorators import membership_required, roles_required

bp = Blueprint("admin", __name__, url_prefix="/admin")


def _has_active_membership(user_id: int, role: str, institution_id: int) -> bool:
    return any(
        item.institution_id == institution_id and item.membership_role == role
        for item in InstitutionMembership.query.filter_by(
            user_id=user_id, status="active"
        )
    )


def _page_args() -> tuple[int, int]:
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(50, max(1, request.args.get("per_page", 20, type=int)))
    return page, per_page


def _assignment_dict(assignment: StudentCounsellorAssignment) -> dict:
    counsellor = assignment.counsellor
    return {
        "id": assignment.id,
        "counsellor_profile_id": assignment.counsellor_profile_id,
        "counsellor_name": counsellor.user.full_name if counsellor and counsellor.user else None,
        "is_active": assignment.is_active,
    }


def _student_dict(user: User) -> dict:
    profile = user.student_profile
    user_data = user.to_dict()
    user_data["is_active"] = user.is_active
    return {
        "id": profile.id,
        "user": user_data,
        "state": profile.state,
        "district": profile.district,
        "tenth_percentage": float(profile.tenth_percentage) if profile.tenth_percentage else None,
        "profile_completion": profile.completion_percent(),
        "onboarding_completed": profile.onboarding_completed,
        "recommendation_count": len(profile.recommendations),
        "skill_gap_count": len(profile.skill_gap_reports),
        "roadmap_count": len(profile.roadmaps),
        "counsellors": [_assignment_dict(item) for item in profile.counsellor_assignments],
    }


@bp.get("/overview")
@login_required
@roles_required("admin")
def overview():
    counts = {
        "users": User.query.count(),
        "students": User.query.filter_by(role="student").count(),
        "counsellors": User.query.filter_by(role="counsellor").count(),
        "careers": Career.query.count(),
        "pathways": EducationPathway.query.count(),
        "courses": Course.query.count(),
        "resources": LearningResource.query.count(),
        "recommendations": Recommendation.query.count(),
        "skill_gap_reports": SkillGapReport.query.count(),
        "pending_accounts": User.query.filter_by(is_email_verified=False).count(),
    }
    recent_query = ActivityLog.query
    membership = current_membership()
    if membership:
        recent_query = recent_query.filter_by(institution_id=membership.institution_id)
    else:
        # A platform admin without an institution membership sees only their own
        # audit trail, never other users' activity details.
        recent_query = recent_query.filter_by(user_id=current_user.id)
    recent = recent_query.order_by(ActivityLog.created_at.desc()).limit(10).all()
    return jsonify({"overview": counts, "recent_activity": [item.to_dict() for item in recent], "model": model_status()})


@bp.get("/students")
@login_required
@roles_required("admin")
@membership_required("institution_admin")
def list_students():
    institution_id = require_tenant()
    query = (
        User.query.join(InstitutionMembership, InstitutionMembership.user_id == User.id)
        .join(
            StudentSchoolConsent,
            (StudentSchoolConsent.user_id == User.id)
            & (StudentSchoolConsent.institution_id == institution_id),
        )
        .filter(
            User.role == "student",
            InstitutionMembership.institution_id == institution_id,
            InstitutionMembership.membership_role == "student",
            InstitutionMembership.status == "active",
            User.consent_data_collection.is_(True),
            StudentSchoolConsent.withdrawn_at.is_(None),
            StudentSchoolConsent.school_participation.is_(True),
            StudentSchoolConsent.data_sharing.is_(True),
            or_(
                StudentSchoolConsent.guardian_required.is_(False),
                StudentSchoolConsent.guardian_consent.is_(True),
            ),
        )
    )
    search = request.args.get("q")
    if search:
        query = query.filter(
            User.full_name.ilike(f"%{search}%") | User.email.ilike(f"%{search}%")
        )
    page, per_page = _page_args()
    pagination = query.order_by(User.created_at.desc()).paginate(page=page, per_page=per_page, error_out=False)
    return jsonify(
        {
            "students": [_student_dict(user) for user in pagination.items],
            "total": pagination.total,
            "page": page,
            "per_page": per_page,
        }
    )


@bp.get("/students/<int:profile_id>")
@login_required
@roles_required("admin")
@membership_required("institution_admin")
def student_detail(profile_id: int):
    profile = require_student_access(profile_id)
    if profile is None:
        raise ApiError("Student profile not found.", 404, "not_found")
    return jsonify(
        {
            "student": _student_dict(profile.user),
            "profile": profile.to_dict(include_user=True),
            "recommendations": [item.to_dict() for item in profile.recommendations],
            "skill_gap_reports": [item.to_dict() for item in profile.skill_gap_reports],
            "roadmaps": [item.to_dict() for item in profile.roadmaps],
        }
    )


@bp.patch("/users/<int:user_id>/status")
@login_required
@roles_required("admin")
@membership_required("institution_admin")
def set_user_status(user_id: int):
    institution_id = require_tenant()
    user = db.session.get(User, user_id)
    if user is None or not any(
        item.institution_id == institution_id
        for item in InstitutionMembership.query.filter_by(
            user_id=user_id, status="active"
        )
    ):
        raise ApiError("User not found.", 404, "not_found")
    if user.role == "student" and active_school_consent(user.id, institution_id) is None:
        raise ApiError(
            "This student has not granted active school consent.", 403, "forbidden"
        )
    if user.id == current_user.id:
        raise ApiError("You cannot change your own account status.", 400, "validation_error")
    payload = request.get_json(silent=True) or {}
    if "is_active" not in payload:
        raise ApiError("is_active is required.", 400, "validation_error")
    new_status = as_bool(payload.get("is_active"), user.is_active)
    status_changed = new_status != user.is_active
    if status_changed:
        user.is_active = new_status
        # Status changes are security events: no existing session may survive.
        user.session_version += 1
    log_activity(
        current_user.id,
        "user_status_changed",
        {"user_id": user.id, "is_active": user.is_active, "sessions_invalidated": status_changed},
    )
    db.session.commit()
    user_data = user.to_dict()
    user_data["is_active"] = user.is_active
    return jsonify({"message": "Account status updated.", "user": user_data})


@bp.get("/counsellors")
@login_required
@roles_required("admin")
@membership_required("institution_admin")
def list_counsellors():
    institution_id = require_tenant()
    users = (
        User.query.join(InstitutionMembership, InstitutionMembership.user_id == User.id)
        .filter(
            User.role == "counsellor",
            InstitutionMembership.institution_id == institution_id,
            InstitutionMembership.membership_role == "counsellor",
            InstitutionMembership.status == "active",
        )
        .order_by(User.full_name)
        .all()
    )
    return jsonify(
        {
            "counsellors": [
                {
                    "profile": user.counsellor_profile.to_dict(include_user=True) if user.counsellor_profile else None,
                    "user": user.to_dict(),
                    "active_assignments": sum(
                        1 for item in user.counsellor_profile.assignments if item.is_active
                    ) if user.counsellor_profile else 0,
                }
                for user in users
            ]
        }
    )


@bp.post("/counsellors")
@login_required
@roles_required("admin")
@membership_required("institution_admin")
def create_counsellor():
    payload = request.get_json(silent=True) or {}
    require_fields(payload, "full_name", "email", "password", "confirm_password")
    if payload["password"] != payload["confirm_password"]:
        raise ApiError("Passwords do not match.", 400, "validation_error")
    valid, message = validate_password(payload["password"])
    if not valid:
        raise ApiError(message, 400, "weak_password")
    email = normalise_email(payload["email"])
    if not is_valid_email(email):
        raise ApiError("Enter a valid email address.", 400, "validation_error")
    if find_user_by_email(email):
        raise ApiError("An account with this email already exists.", 409, "email_exists")

    user = User(
        full_name=payload["full_name"].strip(),
        email=email,
        role="counsellor",
        is_email_verified=True,
        is_active=True,
        consent_data_collection=True,
        password_hash="",
    )
    user.set_password(payload["password"])
    user.counsellor_profile = CounsellorProfile(
        specialization=(payload.get("specialization") or "")[:150] or None,
        qualifications=(payload.get("qualifications") or "")[:500] or None,
        bio=(payload.get("bio") or "")[:1000] or None,
        is_active=True,
    )
    db.session.add(user)
    db.session.flush()
    db.session.add(
        InstitutionMembership(
            user_id=user.id,
            institution_id=require_tenant(),
            membership_role="counsellor",
            status="active",
        )
    )
    log_activity(current_user.id, "counsellor_created", {"email": email})
    db.session.commit()
    return jsonify({"message": "Counsellor account created.", "counsellor": user.to_dict()}), 201


@bp.post("/assignments")
@login_required
@roles_required("admin")
@membership_required("institution_admin")
def assign_counsellor():
    institution_id = require_tenant()
    payload = request.get_json(silent=True) or {}
    require_fields(payload, "student_profile_id", "counsellor_profile_id")
    try:
        student_id = int(payload["student_profile_id"])
        counsellor_id = int(payload["counsellor_profile_id"])
    except (TypeError, ValueError):
        raise ApiError("Invalid assignment identifiers.", 400, "validation_error")

    student = db.session.get(StudentProfile, student_id)
    counsellor = db.session.get(CounsellorProfile, counsellor_id)
    if student is None or counsellor is None:
        raise ApiError("Student or counsellor not found.", 404, "not_found")
    if not _has_active_membership(student.user_id, "student", institution_id):
        raise ApiError("Student is not an active member of this institution.", 404, "not_found")
    if active_school_consent(student.user_id, institution_id) is None:
        raise ApiError(
            "The student has not granted active school consent.", 403, "forbidden"
        )
    if not _has_active_membership(counsellor.user_id, "counsellor", institution_id):
        raise ApiError("Counsellor is not an active member of this institution.", 404, "not_found")
    existing = StudentCounsellorAssignment.query.filter_by(
        student_profile_id=student_id,
        counsellor_profile_id=counsellor_id,
        institution_id=institution_id,
    ).first()
    if existing:
        existing.is_active = as_bool(payload.get("is_active"), True)
        assignment = existing
    else:
        assignment = StudentCounsellorAssignment(
            student_profile_id=student_id,
            counsellor_profile_id=counsellor_id,
            assigned_by_user_id=current_user.id,
            institution_id=institution_id,
            is_active=True,
        )
        db.session.add(assignment)
    log_activity(current_user.id, "counsellor_assigned", {"student_profile_id": student_id, "counsellor_profile_id": counsellor_id})
    db.session.commit()
    return jsonify({"message": "Assignment saved.", "assignment": _assignment_dict(assignment)}), 201


@bp.delete("/assignments/<int:assignment_id>")
@login_required
@roles_required("admin")
@membership_required("institution_admin")
def remove_assignment(assignment_id: int):
    assignment = db.session.get(StudentCounsellorAssignment, assignment_id)
    if assignment is None or assignment.institution_id != require_tenant():
        raise ApiError("Assignment not found.", 404, "not_found")
    student_profile = db.session.get(StudentProfile, assignment.student_profile_id)
    if student_profile is not None and active_school_consent(
        student_profile.user_id, assignment.institution_id
    ) is None:
        raise ApiError(
            "This student has not granted active school consent.", 403, "forbidden"
        )
    db.session.delete(assignment)
    log_activity(current_user.id, "counsellor_unassigned", {"assignment_id": assignment_id})
    db.session.commit()
    return jsonify({"message": "Assignment removed."})


@bp.get("/careers")
@login_required
@roles_required("admin")
def list_all_careers():
    careers = Career.query.order_by(Career.name).all()
    return jsonify({"careers": [career.to_dict(include_details=True) for career in careers]})


@bp.patch("/careers/<int:career_id>")
@login_required
@roles_required("admin")
def update_career(career_id: int):
    career = db.session.get(Career, career_id)
    if career is None:
        raise ApiError("Career not found.", 404, "not_found")
    payload = request.get_json(silent=True) or {}
    if not payload:
        return jsonify({"message": "No changes supplied.", "career": career.to_dict(include_details=True)})
    updated = catalogue_service.update_career(career, payload, current_user.id)
    return jsonify({"message": "Career updated.", "career": updated.to_dict(include_details=True)})


@bp.get("/catalogue/options")
@login_required
@roles_required("admin")
def catalogue_options():
    return jsonify(catalogue_service.catalogue_options())


@bp.post("/careers")
@login_required
@roles_required("admin")
def create_career():
    payload = request.get_json(silent=True) or {}
    career = catalogue_service.create_career(payload, current_user.id)
    return jsonify({"message": "Career created.", "career": career.to_dict(include_details=True)}), 201


@bp.delete("/careers/<int:career_id>")
@login_required
@roles_required("admin")
def delete_career(career_id: int):
    career = catalogue_service._get_or_404(Career, career_id)
    catalogue_service.delete_career(career, current_user.id)
    return jsonify({"message": "Career deleted."})


@bp.patch("/careers/<int:career_id>/eligibility")
@login_required
@roles_required("admin")
def update_career_eligibility(career_id: int):
    career = catalogue_service._get_or_404(Career, career_id)
    payload = request.get_json(silent=True) or {}
    updated = catalogue_service.update_eligibility(career, payload, current_user.id)
    return jsonify({"message": "Eligibility information updated.", "career": updated.to_dict(include_details=True)})


@bp.get("/careers/<int:career_id>/required-skills")
@login_required
@roles_required("admin")
def list_required_skills(career_id: int):
    career = catalogue_service._get_or_404(Career, career_id)
    return jsonify(
        {
            "required_skills": [
                catalogue_service.required_skill_dict(link)
                for link in sorted(career.required_skills, key=lambda link: (link.priority, link.skill_id))
            ]
        }
    )


@bp.put("/careers/<int:career_id>/required-skills")
@login_required
@roles_required("admin")
def replace_required_skills(career_id: int):
    career = catalogue_service._get_or_404(Career, career_id)
    payload = (request.get_json(silent=True) or {}).get("required_skills")
    required_skills = catalogue_service.set_required_skills(career, payload, current_user.id)
    return jsonify({"message": "Required skills updated.", "required_skills": required_skills})


@bp.get("/pathways")
@login_required
@roles_required("admin")
def list_pathways():
    items = EducationPathway.query.order_by(EducationPathway.name).all()
    return jsonify({"pathways": [item.to_dict() for item in items]})


@bp.post("/pathways")
@login_required
@roles_required("admin")
def create_pathway():
    item = catalogue_service.create_pathway(request.get_json(silent=True) or {}, current_user.id)
    return jsonify({"message": "Pathway created.", "pathway": item.to_dict()}), 201


@bp.patch("/pathways/<int:item_id>")
@login_required
@roles_required("admin")
def update_pathway(item_id: int):
    item = catalogue_service._get_or_404(EducationPathway, item_id)
    updated = catalogue_service.update_pathway(item, request.get_json(silent=True) or {}, current_user.id)
    return jsonify({"message": "Pathway updated.", "pathway": updated.to_dict()})


@bp.delete("/pathways/<int:item_id>")
@login_required
@roles_required("admin")
def delete_pathway(item_id: int):
    item = catalogue_service._get_or_404(EducationPathway, item_id)
    catalogue_service.delete_pathway(item, current_user.id)
    return jsonify({"message": "Pathway deleted."})


@bp.get("/courses")
@login_required
@roles_required("admin")
def list_courses():
    items = Course.query.order_by(Course.name).all()
    return jsonify({"courses": [item.to_dict() for item in items]})


@bp.post("/courses")
@login_required
@roles_required("admin")
def create_course():
    item = catalogue_service.create_course(request.get_json(silent=True) or {}, current_user.id)
    return jsonify({"message": "Course created.", "course": item.to_dict()}), 201


@bp.patch("/courses/<int:item_id>")
@login_required
@roles_required("admin")
def update_course(item_id: int):
    item = catalogue_service._get_or_404(Course, item_id)
    updated = catalogue_service.update_course(item, request.get_json(silent=True) or {}, current_user.id)
    return jsonify({"message": "Course updated.", "course": updated.to_dict()})


@bp.delete("/courses/<int:item_id>")
@login_required
@roles_required("admin")
def delete_course(item_id: int):
    item = catalogue_service._get_or_404(Course, item_id)
    catalogue_service.delete_course(item, current_user.id)
    return jsonify({"message": "Course deleted."})


@bp.get("/skills")
@login_required
@roles_required("admin")
def list_skills():
    items = Skill.query.order_by(Skill.name).all()
    return jsonify({"skills": [item.to_dict() for item in items]})


@bp.post("/skills")
@login_required
@roles_required("admin")
def create_skill():
    item = catalogue_service.create_skill(request.get_json(silent=True) or {}, current_user.id)
    return jsonify({"message": "Skill created.", "skill": item.to_dict()}), 201


@bp.patch("/skills/<int:item_id>")
@login_required
@roles_required("admin")
def update_skill(item_id: int):
    item = catalogue_service._get_or_404(Skill, item_id)
    updated = catalogue_service.update_skill(item, request.get_json(silent=True) or {}, current_user.id)
    return jsonify({"message": "Skill updated.", "skill": updated.to_dict()})


@bp.delete("/skills/<int:item_id>")
@login_required
@roles_required("admin")
def delete_skill(item_id: int):
    item = catalogue_service._get_or_404(Skill, item_id)
    catalogue_service.delete_skill(item, current_user.id)
    return jsonify({"message": "Skill deleted."})


@bp.get("/learning-resources")
@login_required
@roles_required("admin")
def list_resources():
    items = LearningResource.query.order_by(LearningResource.title).all()
    return jsonify({"resources": [item.to_dict() for item in items]})


@bp.post("/learning-resources")
@login_required
@roles_required("admin")
def create_resource():
    item = catalogue_service.create_resource(request.get_json(silent=True) or {}, current_user.id)
    return jsonify({"message": "Learning resource created.", "resource": item.to_dict()}), 201


@bp.patch("/learning-resources/<int:item_id>")
@login_required
@roles_required("admin")
def update_resource(item_id: int):
    item = catalogue_service._get_or_404(LearningResource, item_id)
    updated = catalogue_service.update_resource(item, request.get_json(silent=True) or {}, current_user.id)
    return jsonify({"message": "Learning resource updated.", "resource": updated.to_dict()})


@bp.delete("/learning-resources/<int:item_id>")
@login_required
@roles_required("admin")
def delete_resource(item_id: int):
    item = catalogue_service._get_or_404(LearningResource, item_id)
    catalogue_service.delete_resource(item, current_user.id)
    return jsonify({"message": "Learning resource deleted."})


@bp.get("/activity")
@login_required
@roles_required("admin")
@membership_required("institution_admin")
def activity_log():
    page, per_page = _page_args()
    pagination = ActivityLog.query.filter_by(institution_id=require_tenant()).order_by(
        ActivityLog.created_at.desc()
    ).paginate(
        page=page, per_page=per_page, error_out=False
    )
    return jsonify(
        {
            "activity": [item.to_dict() for item in pagination.items],
            "total": pagination.total,
            "page": page,
            "per_page": per_page,
        }
    )
