import os

from datetime import timedelta
from dotenv import load_dotenv
from flask import Flask, render_template, g, request
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import inspect

from models import db, Service
from auth import auth, audit
from tickets import tickets
from staff import staff
from reviews import reviews
from statistics_view import statistics

load_dotenv()

app = Flask(__name__)

app.config.update(
    SECRET_KEY=os.environ["SECRET_KEY"],
    SQLALCHEMY_DATABASE_URI=os.environ["DATABASE_URL"],
    SQLALCHEMY_ENGINE_OPTIONS={
        "hide_parameters": True
    },
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=2),
    MAX_CONTENT_LENGTH=32768
)

db.init_app(app)

app.register_blueprint(auth)
app.register_blueprint(tickets)
app.register_blueprint(staff)
app.register_blueprint(reviews)
app.register_blueprint(statistics)

CSRFProtect(app)


@app.after_request
def security_headers(response):

    response.headers["Cache-Control"] = "no-store"

    response.headers["X-Content-Type-Options"] = "nosniff"

    response.headers["Referrer-Policy"] = "same-origin"

    if request.endpoint == "index":
        script_policy = "script-src 'self'; "
    else:
        script_policy = "script-src 'none'; "

    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        + script_policy +
        "object-src 'none'; "
        "frame-ancestors 'none'; "
        "base-uri 'none'; "
        "form-action 'self'"
    )

    return response


@app.errorhandler(400)
@app.errorhandler(403)
def access_error(error):

    db.session.rollback()

    g.user = getattr(g, "user", None)

    audit(f"Отказ HTTP {error.code}")

    db.session.commit()

    if error.code == 403:
        return "Доступ запрещён", 403

    return "Некорректный запрос", 400


@app.cli.command("init-db")
def init_db():

    db.create_all()

    tables = inspect(db.engine).get_table_names()

    print("Таблицы успешно созданы:")

    for table in tables:
        print(table)


@app.cli.command("seed-services")
def seed_services():

    prices = [
        ("Сантехник", "Замена смесителя", 1500),
        ("Сантехник", "Устранение засора", 1200),
        ("Сантехник", "Ремонт бачка", 900),
        ("Электрик", "Установка розетки", 650),
        ("Электрик", "Подключение люстры", 1300),
        ("Электрик", "Диагностика проводки", 1000)
    ]

    for trade, title, price in prices:

        if not Service.query.filter_by(title=title).first():

            db.session.add(
                Service(
                    trade=trade,
                    title=title,
                    price=price
                )
            )

    db.session.commit()

    print("Каталог услуг успешно заполнен.")


@app.route("/")
def index():

    services = Service.query.order_by(Service.id).all()

    return render_template(
        "index.html",
        services=services
    )


if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False,
        ssl_context=(
            "certs/server.pem",
            "certs/server-key.pem"
        )
    )