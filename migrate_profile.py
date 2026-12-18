from app import app
from models import db
from sqlalchemy import text

with app.app_context():
    db.session.execute(text(
        "ALTER TABLE account ADD COLUMN IF NOT EXISTS profile BYTEA"
    ))

    db.session.commit()

print("Таблица пользователей обновлена.")