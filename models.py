from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(60), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="staff")  # admin | staff
    created_at = db.Column(db.DateTime, default=datetime.now)


class Ticket(db.Model):
    __tablename__ = "tickets"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False, index=True)
    holder_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120))
    phone = db.Column(db.String(30))
    ticket_type = db.Column(db.String(20), nullable=False, default="student")
    price = db.Column(db.Numeric(8, 2), nullable=False, default=0)  # unused; kept so existing databases still work
    status = db.Column(db.String(10), nullable=False, default="issued")  # issued | used
    created_at = db.Column(db.DateTime, default=datetime.now)
    used_at = db.Column(db.DateTime)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"))

    winner = db.relationship("Winner", backref="ticket", uselist=False)


class ScanLog(db.Model):
    __tablename__ = "scan_logs"
    id = db.Column(db.Integer, primary_key=True)
    ticket_code = db.Column(db.String(40), nullable=False)
    result = db.Column(db.String(10), nullable=False)  # valid | used | invalid
    scanned_at = db.Column(db.DateTime, default=datetime.now)
    scanned_by = db.Column(db.Integer, db.ForeignKey("users.id"))

    user = db.relationship("User")


class Winner(db.Model):
    __tablename__ = "winners"
    id = db.Column(db.Integer, primary_key=True)
    ticket_id = db.Column(db.Integer, db.ForeignKey("tickets.id"), unique=True, nullable=False)
    prize = db.Column(db.String(120), nullable=False)
    drawn_at = db.Column(db.DateTime, default=datetime.now)
