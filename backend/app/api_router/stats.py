from fastapi import APIRouter, Depends

from .. import db, security

router = APIRouter(tags=["aggregate statistics"])

def _suppressed(rows: list[dict], key: str) -> list[dict]:
    return [{key: row[key], "count": row["count"] if row["count"] >= 5 else "<5"}
            for row in rows]

@router.get("/stats")
def statistics(role: dict = Depends(security.require_role("admin"))):
    tiers = db.run("SELECT tier,COUNT(*) AS count FROM l2_requests GROUP BY tier ORDER BY tier", all=True)
    channels = db.run("SELECT channel,COUNT(*) AS count FROM l2_requests GROUP BY channel ORDER BY channel", all=True)
    weeks = db.run("SELECT strftime('%Y-W%W',day) AS week,COUNT(*) AS count "
                   "FROM l2_requests GROUP BY week ORDER BY week", all=True)
    referrals = db.run("SELECT status,COUNT(*) AS count FROM referrals GROUP BY status ORDER BY status", all=True)
    security.audit(role, "view_stats")
    return {
        "by_tier": _suppressed(tiers, "tier"),
        "by_channel": _suppressed(channels, "channel"),
        "by_week": _suppressed(weeks, "week"),
        "by_referral_status": _suppressed(referrals, "status"),
    }