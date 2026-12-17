"""Small web front end for the triage engine.

Run:  python app.py   then open http://127.0.0.1:5000
"""
import os
from datetime import datetime

from flask import Flask, g, jsonify, redirect, render_template, request, url_for

from triage import triage
from triage import store
from triage.engine import FIRST_STEPS
from triage.sla import due_time

app = Flask(__name__)
app.config["DB_PATH"] = os.environ.get("TRIAGE_DB", "tickets.db")
# people whose tickets jump one level, e.g. directors or the front desk
VIPS = {n.strip().lower() for n in os.environ.get("TRIAGE_VIPS", "").split(",") if n.strip()}


def db():
    if "db" not in g:
        g.db = store.connect(app.config["DB_PATH"])
    return g.db


@app.teardown_appcontext
def close_db(_):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def create_ticket(requester, text):
    created = datetime.now()
    result = triage(text, requester=requester, vip=requester.lower() in VIPS,
                    created=created, open_tickets=store.open_texts(db()))
    ticket_id = store.add(db(), requester, text, result, created)
    return ticket_id, result


@app.route("/")
def index():
    now = datetime.now().isoformat(timespec="seconds")
    return render_template("queue.html", tickets=store.queue(db()), stats=store.stats(db()), now=now)


@app.route("/new", methods=["POST"])
def new_ticket():
    requester = request.form.get("requester", "").strip() or "Unknown"
    text = request.form.get("text", "").strip()
    if not text:
        return redirect(url_for("index"))
    ticket_id, _ = create_ticket(requester, text)
    return redirect(url_for("ticket", ticket_id=ticket_id))


@app.route("/ticket/<int:ticket_id>")
def ticket(ticket_id):
    t = store.get(db(), ticket_id)
    if t is None:
        return "No such ticket", 404
    return render_template("ticket.html", t=t, steps=FIRST_STEPS[t["category"]],
                           categories=sorted(FIRST_STEPS), now=datetime.now().isoformat(timespec="seconds"))


@app.route("/ticket/<int:ticket_id>/update", methods=["POST"])
def update_ticket(ticket_id):
    t = store.get(db(), ticket_id)
    if t is None:
        return "No such ticket", 404
    fields = {}
    if request.form.get("close"):
        fields["status"] = "closed"
    category = request.form.get("category")
    priority = request.form.get("priority")
    if category in FIRST_STEPS and category != t["category"]:
        fields["category"] = category
        fields["needs_review"] = 0
    if priority in ("P1", "P2", "P3", "P4") and priority != t["priority"]:
        fields["priority"] = priority
        # a new priority means a new deadline, counted from when it was logged
        fields["due"] = due_time(priority, datetime.fromisoformat(t["created"])).isoformat(timespec="seconds")
    store.update(db(), ticket_id, **fields)
    if fields.get("status") == "closed":
        return redirect(url_for("index"))
    return redirect(url_for("ticket", ticket_id=ticket_id))


@app.route("/api/triage", methods=["POST"])
def api_triage():
    """Classify without saving. Handy for connecting a form, a chatbot or n8n."""
    data = request.get_json(silent=True) or {}
    text = (data.get("text") or "").strip()
    if not text:
        return jsonify(error="text is required"), 400
    return jsonify(triage(text, requester=data.get("requester", "there")).to_dict())


@app.route("/api/tickets", methods=["POST"])
def api_create():
    data = request.get_json(silent=True) or {}
    text = (data.get("text") or "").strip()
    if not text:
        return jsonify(error="text is required"), 400
    ticket_id, result = create_ticket(data.get("requester", "Unknown"), text)
    return jsonify(id=ticket_id, **result.to_dict()), 201


if __name__ == "__main__":
    app.run(debug=False)
