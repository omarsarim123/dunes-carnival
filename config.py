import os
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


_DB_URL = os.getenv("DATABASE_URL", "sqlite:///" + os.path.join(BASE_DIR, "carnival.db"))
if _DB_URL.startswith("postgres://"):
    _DB_URL = _DB_URL.replace("postgres://", "postgresql://", 1)


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-me")
    SQLALCHEMY_DATABASE_URI = _DB_URL
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
    TICKET_FOLDER = os.path.join(BASE_DIR, "static", "tickets")
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    # First-run admin account (created only if no users exist)
    ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "dunes2026")

    TICKET_TYPES = {
        "student": {"label": "Student", "color": "#0ea5e9", "dark": "#0369a1", "text": "#ffffff"},
        "teacher": {"label": "Teacher", "color": "#10b981", "dark": "#047857", "text": "#ffffff"},
        "parent":  {"label": "Parent",  "color": "#f97316", "dark": "#c2410c", "text": "#ffffff"},
        "guest":   {"label": "Guest",   "color": "#fbbf24", "dark": "#d97706", "text": "#1a1200"},
    }

    # Printed on every ticket
    EVENT = {
        "school": "Dunes International School Dhahran",
        "title_1": "Dunes",
        "title_2": "Carnival",
        "year": "'26",
        "when": "Dec 5, 2026 • 10AM–6PM",
        "venue": "DIS Dhahran Campus",
        "code_prefix": "DIS-2026-",
    }
