import csv
import io
import os
import random
import secrets
from datetime import datetime
from functools import wraps

import qrcode
from flask import (Flask, Response, abort, flash, jsonify, redirect,
                   render_template, request, send_file, session, url_for)
from sqlalchemy import func
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config
from models import ScanLog, Ticket, User, Winner, db

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)



# ---------------------------------------------------------------- helpers
def init_app_data():
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(app.config["TICKET_FOLDER"], exist_ok=True)
    db.create_all()
    if User.query.count() == 0:
        db.session.add(User(
            username=app.config["ADMIN_USERNAME"],
            password_hash=generate_password_hash(app.config["ADMIN_PASSWORD"]),
            role="admin",
        ))
        db.session.commit()


def current_user():
    uid = session.get("user_id")
    return db.session.get(User, uid) if uid else None


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            if request.path.startswith("/api/"):
                return jsonify(ok=False, message="Please sign in again."), 401
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if current_user().role != "admin":
            if request.path.startswith("/api/"):
                return jsonify(ok=False, message="Admins only."), 403
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def new_code():
    """Codes look like DIS-2026-4847."""
    prefix = app.config["EVENT"]["code_prefix"]
    while True:
        code = f"{prefix}{secrets.randbelow(10000):04d}"
        if not Ticket.query.filter_by(code=code).first():
            return code


def qr_png(code):
    buf = io.BytesIO()
    qrcode.make(code, box_size=10, border=2).save(buf, format="PNG")
    buf.seek(0)
    return buf


@app.context_processor
def inject_globals():
    return {
        "me": current_user(),
        "TICKET_TYPES": app.config["TICKET_TYPES"],
        "EVENT": app.config["EVENT"],
    }


@app.errorhandler(403)
def forbidden(_):
    return render_template("login.html", error="That page is for admins only."), 403


# ----------------------------------------------------------------- auth
@app.route("/")
def index():
    return redirect(url_for("dashboard" if current_user() else "login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user():
        return redirect(url_for("dashboard"))
    error = None
    if request.method == "POST":
        user = User.query.filter_by(username=request.form.get("username", "").strip()).first()
        if user and check_password_hash(user.password_hash, request.form.get("password", "")):
            session.clear()
            session["user_id"] = user.id
            nxt = request.args.get("next", "")
            return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else url_for("dashboard"))
        error = "Wrong username or password."
    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ------------------------------------------------------------ dashboard
@app.route("/dashboard")
@login_required
def dashboard():
    total = Ticket.query.count()
    used = Ticket.query.filter_by(status="used").count()
    by_type = dict(db.session.query(Ticket.ticket_type, func.count(Ticket.id))
                   .group_by(Ticket.ticket_type).all())
    recent_scans = ScanLog.query.order_by(ScanLog.scanned_at.desc()).limit(8).all()
    recent_tickets = Ticket.query.order_by(Ticket.created_at.desc()).limit(6).all()
    return render_template(
        "dashboard.html", total=total, used=used, waiting=total - used,
        by_type=by_type,
        recent_scans=recent_scans, recent_tickets=recent_tickets,
    )


# --------------------------------------------------------------- tickets
@app.route("/ticket", methods=["GET", "POST"])
@login_required
def ticket():
    if request.method == "POST":
        name = request.form.get("holder_name", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        ttype = request.form.get("ticket_type", "student")
        if not name:
            flash("Enter the name of the ticket holder.", "error")
            return redirect(url_for("ticket"))
        if not email or "@" not in email:
            flash("Enter a valid email address for the ticket.", "error")
            return redirect(url_for("ticket"))
        if ttype not in app.config["TICKET_TYPES"]:
            flash("Pick a ticket type from the list.", "error")
            return redirect(url_for("ticket"))
        t = Ticket(
            code=new_code(), holder_name=name[:120], email=email[:120], phone=phone[:30],
            ticket_type=ttype,
            created_by=current_user().id,
        )
        db.session.add(t)
        db.session.commit()
        flash(f"Ticket {t.code} issued.", "ok")
        return redirect(url_for("ticket", code=t.code))

    shown = None
    if request.args.get("code"):
        shown = Ticket.query.filter_by(code=request.args["code"].upper()).first()
    return render_template("ticket.html", shown=shown)


@app.route("/qr/<code>.png")
@login_required
def qr_image(code):
    return send_file(qr_png(code.upper()), mimetype="image/png")


# --------------------------------------------------------------- scanner
@app.route("/scanner")
@login_required
def scanner():
    return render_template("scanner.html")


@app.post("/api/scan")
@login_required
def api_scan():
    data = request.get_json(silent=True) or {}
    code = (data.get("code") or "").strip().upper()
    t = Ticket.query.filter_by(code=code).first() if code else None

    if not t:
        result, message = "invalid", "No ticket with this code."
    elif t.status == "used":
        result = "used"
        message = f"Already used on {t.used_at.strftime('%d %b at %H:%M')}."
    else:
        t.status, t.used_at = "used", datetime.now()
        result, message = "valid", "Welcome in."

    db.session.add(ScanLog(ticket_code=code or "(empty)", result=result,
                           scanned_by=current_user().id))
    db.session.commit()
    return jsonify(
        ok=result == "valid", result=result, message=message, code=code,
        holder=t.holder_name if t else None,
        ticket_type=app.config["TICKET_TYPES"].get(t.ticket_type, {}).get("label") if t else None,
    )


# --------------------------------------------------------------- records
def filtered_tickets():
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "")
    query = Ticket.query
    if q:
        like = f"%{q}%"
        query = query.filter(db.or_(Ticket.code.ilike(like),
                                    Ticket.holder_name.ilike(like),
                                    Ticket.email.ilike(like),
                                    Ticket.phone.ilike(like)))
    if status in ("issued", "used"):
        query = query.filter_by(status=status)
    return query.order_by(Ticket.created_at.desc())


@app.route("/records")
@login_required
def records():
    tickets = filtered_tickets().limit(500).all()
    logs = ScanLog.query.order_by(ScanLog.scanned_at.desc()).limit(50).all()
    return render_template("records.html", tickets=tickets, logs=logs,
                           q=request.args.get("q", ""), status=request.args.get("status", ""))


@app.route("/records/export")
@admin_required
def export_records():
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["code", "holder", "email", "phone", "type", "status", "issued_at", "used_at"])
    for t in filtered_tickets().all():
        w.writerow([t.code, t.holder_name, t.email, t.phone, t.ticket_type, t.status,
                    t.created_at, t.used_at or ""])
    return Response("\ufeff" + buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=dunes-carnival-tickets.csv"})


# ------------------------------------------------------------ lucky draw
def eligible_query():
    """Checked-in tickets that haven't won yet."""
    won_ids = db.select(Winner.ticket_id)
    return Ticket.query.filter(Ticket.status == "used", ~Ticket.id.in_(won_ids))


@app.route("/luckydraw")
@admin_required
def luckydraw():
    winners = Winner.query.order_by(Winner.drawn_at.desc()).all()
    names = [t.holder_name for t in eligible_query().limit(60).all()]
    return render_template("luckydraw.html", winners=winners,
                           eligible=eligible_query().count(), names=names)


@app.post("/api/luckydraw")
@admin_required
def api_luckydraw():
    prize = (request.get_json(silent=True) or {}).get("prize", "").strip() or "Surprise prize"
    pool = eligible_query().all()
    if not pool:
        return jsonify(ok=False, message="No checked-in tickets left to draw from."), 409
    t = random.SystemRandom().choice(pool)
    db.session.add(Winner(ticket_id=t.id, prize=prize[:120]))
    db.session.commit()
    return jsonify(ok=True, name=t.holder_name, code=t.code, prize=prize[:120],
                   remaining=len(pool) - 1)


@app.post("/luckydraw/reset")
@admin_required
def reset_winners():
    Winner.query.delete()
    db.session.commit()
    flash("Winners cleared. Everyone checked in is eligible again.", "ok")
    return redirect(url_for("luckydraw"))


with app.app_context():
    init_app_data()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
