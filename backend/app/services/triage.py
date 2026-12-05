import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data" / "triage.json"
FIXED_DATA = Path(__file__).resolve().parents[2] / "data" / "nejat_fixed_text.json"


def load_config():
    with DATA.open(encoding="utf-8-sig") as file:
        return json.load(file)


def load_fixed_text():
    with FIXED_DATA.open(encoding="utf-8-sig") as file:
        return json.load(file)


def compute_level(answers, config=None):
    """Return the highest urgency reached and the associated content categories."""
    config = config or load_config()
    reached = []

    for question in config["questions"]:
        choice = answers.get(question["id"])
        if choice is None:
            continue

        level = question.get("sets_level", {}).get(choice)
        if level is not None:
            reached.append(level)

    level = min(reached) if reached else config["default_level"]

    return level, config["levels"][str(level)]["show"]


def localized_config(language="en"):
    config = load_config()
    questions = []

    for question in config["questions"]:
        item = {
            "id": question["id"],
            "text": question["text"].get(language, question["text"]["en"]),
            "options": []
        }

        if "options_custom" in question:
            options = question["options_custom"]
        else:
            options = {
                key: config["options"][key]
                for key in question.get("options", [])
            }

        for key, translations in options.items():
            item["options"].append({
                "key": key,
                "label": translations.get(language, translations["en"])
            })

        questions.append(item)

    return {
        "language": language,
        "content_status": config.get("_status", "DRAFT"),
        "default_level": config["default_level"],
        "levels": config["levels"],
        "principles": config.get("_principles", []),
        "questions": questions
    }


def localized_fixed_text(language="en"):
    data = load_fixed_text()

    emergency = data.get("emergency", {})
    quick_exit = data.get("quick_exit", {}).get("label", {})

    return {
        "language": language,
        "content_status": data.get("_status", "DRAFT"),
        "emergency": {
            "title": emergency.get("title", {}).get(
                language, emergency.get("title", {}).get("en", "")
            ),
            "message": (
                "If you may be in immediate danger, contact local "
                "emergency services or a trusted person if it is safe to do so."
            ),
            "message_language": "en"
        },
        "quick_exit": {
            "label": quick_exit.get(language, quick_exit.get("en", "Exit"))
        },
        "hotline_numbers_published": False,
        "consent_text_published": False,
        "review_notice": (
            "Translations require native-speaker review. Hotline numbers "
            "and consent statements are withheld pending verification."
        )
    }
