"""Public catalogue endpoints for careers, pathways and skills."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.models import Career, EducationPathway, Skill

bp = Blueprint("careers", __name__, url_prefix="/careers")


@bp.get("")
def list_careers():
    query = Career.query.filter_by(is_active=True)
    category = request.args.get("category")
    search = request.args.get("q")
    if category:
        query = query.filter(Career.category.ilike(f"%{category}%"))
    if search:
        query = query.filter(
            (Career.name.ilike(f"%{search}%")) | (Career.description.ilike(f"%{search}%"))
        )
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(50, max(1, request.args.get("per_page", 12, type=int)))
    pagination = query.order_by(Career.name).paginate(page=page, per_page=per_page, error_out=False)
    return jsonify(
        {
            "careers": [item.to_dict(include_details=False) for item in pagination.items],
            "total": pagination.total,
            "page": page,
            "per_page": per_page,
            "categories": sorted({item.category for item in Career.query.filter_by(is_active=True).all()}),
            "source_note": (
                "Catalogue records are labelled indicative or verified. Indicative entries require "
                "independent confirmation; verified entries include an admin-reviewed source reference."
            ),
        }
    )


@bp.get("/<slug>")
def career_detail(slug: str):
    career = Career.query.filter_by(slug=slug, is_active=True).first_or_404()
    return jsonify({"career": career.to_dict(include_details=True)})


@bp.get("/pathways")
def list_pathways():
    pathways = EducationPathway.query.filter_by(is_active=True).order_by(EducationPathway.category).all()
    return jsonify({"pathways": [item.to_dict() for item in pathways]})


@bp.get("/skills")
def list_skills():
    skills = Skill.query.order_by(Skill.name).all()
    return jsonify({"skills": [item.to_dict() for item in skills]})
