from fastapi import APIRouter, HTTPException, Query

from app.models.triage_schemas import TriageRequest
from app.services.triage import (
    compute_level,
    load_config,
    localized_config,
    localized_fixed_text,
)

router = APIRouter(prefix="/api/triage", tags=["Triage"])


def validate_answers(answers, config):
    questions = {q["id"]: q for q in config["questions"]}

    for question_id, answer in answers.items():
        if question_id not in questions:
            raise HTTPException(
                status_code=422,
                detail=f"Unknown question: {question_id}"
            )

        question = questions[question_id]

        if "options_custom" in question:
            allowed = set(question["options_custom"])
        else:
            allowed = set(question.get("options", []))

        if answer not in allowed:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid answer for {question_id}"
            )


@router.get("/config")
def get_triage_config(
    language: str = Query(default="en", pattern="^(en|am|om)$")
):
    return localized_config(language)


@router.post("/evaluate")
def evaluate_triage(request: TriageRequest):
    config = load_config()
    validate_answers(request.answers, config)

    level, shows = compute_level(request.answers, config)

    return {
        "language": request.language,
        "level": level,
        "level_id": config["levels"][str(level)]["id"],
        "show": shows,
        "content_status": config.get("_status", "DRAFT"),
        "disclaimer": (
            "This is an informational routing aid, not a professional "
            "risk assessment or emergency-response service."
        )
    }


@router.get("/fixed-text")
def get_fixed_text(
    language: str = Query(default="en", pattern="^(en|am|om)$")
):
    return localized_fixed_text(language)
