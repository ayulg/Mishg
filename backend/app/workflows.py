import datetime as dt, json, secrets
from . import adapters, contact_store, db, security

def create_l2(contact: str, lang: str, needs: list[str], answers: dict, channel: str,
              age_band: str | None = None):
    tier, score, flag = adapters.triage(answers)
    ticket = secrets.token_urlsafe(9)
    day = dt.date.today().isoformat()
    clean_contact = security._clean(contact)
    contact_enc = contact_store.encrypt_contact(ticket, clean_contact)
    contact_hash = security.contact_digest(clean_contact)
    def save(conn):
        conn.execute("INSERT INTO l2_requests VALUES(?,?,?,?,?,?,?)",
                     (ticket, lang, json.dumps(needs), tier, "new", day, channel))
        conn.execute("INSERT INTO l2_contacts(ticket,contact_enc) VALUES(?,?)",
                     (ticket, contact_enc))
        conn.execute("INSERT INTO l2_contact_index(ticket,contact_hash) VALUES(?,?)",
                 (ticket, contact_hash))
        if flag:
            conn.execute("INSERT INTO l2_flags(ticket,flag) VALUES(?,?)", (ticket, flag))
        if age_band == "under18":
            conn.execute("INSERT OR IGNORE INTO l2_flags(ticket,flag) VALUES(?,?)",
                         (ticket, "minor_protocol"))
    db.transaction(save)
    return ticket, tier

def open_ticket_for_contact(contact: str) -> str | None:
    target = security.contact_digest(contact)
    row = db.run("SELECT r.ticket FROM l2_requests AS r "
                 "JOIN l2_contact_index AS i ON i.ticket=r.ticket "
                 "WHERE i.contact_hash=? AND r.status!='closed' LIMIT 1",
                 (target,), one=True)
    return row["ticket"] if row else None

def request_restriction(contact: str, urgent: bool, age_band: str | None = None) -> str | None:
    if urgent:
        return None
    if age_band != "under18" and security.in_cooldown(contact):
        return security.duplicate_action(contact)
    existing_ticket = open_ticket_for_contact(contact)
    if not existing_ticket:
        return None
    action = security.duplicate_action(contact)
    if action == "needs_senior_review":
        db.run("INSERT OR IGNORE INTO l2_flags(ticket,flag) VALUES(?,?)",
               (existing_ticket, "needs_senior_review"))
    return action

def delete_contact_request(ticket: str) -> bool:
    def remove(conn):
        exists = conn.execute("SELECT 1 FROM l2_requests WHERE ticket=?", (ticket,)).fetchone()
        if not exists:
            return False
        conn.execute("UPDATE l2_requests SET status='closed' WHERE ticket=?", (ticket,))
        conn.execute("DELETE FROM l2_contacts WHERE ticket=?", (ticket,))
        conn.execute("DELETE FROM l2_contact_index WHERE ticket=?", (ticket,))
        conn.execute("DELETE FROM l2_flags WHERE ticket=?", (ticket,))
        return True
    removed = db.transaction(remove)
    if removed:
        security.audit("survivor", "delete_request", ticket)
    return removed

def create_referral(ticket: str, service_id: str) -> bool:
    if not db.run("SELECT 1 FROM l2_requests WHERE ticket=?", (ticket,), one=True):
        return False
    if service_id not in {s.get("id") for s in adapters.directory()}:
        return False
    today = dt.date.today().isoformat()
    db.run("INSERT INTO referrals(ticket,service_id,day,status,status_day) VALUES(?,?,?,'sent',?)",
           (ticket, service_id, today, today))
    return True
