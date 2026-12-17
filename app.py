import os

from dotenv import load_dotenv
from flask import Flask
from sqlalchemy import inspect

from models import db, Service

load_dotenv()

app = Flask(__name__)

app.config["SECRET_KEY"] = os.environ["SECRET_KEY"]
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ["DATABASE_URL"]
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "hide_parameters": True
}

db.init_app(app)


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
            service = Service(
                trade=trade,
                title=title,
                price=price
            )

            db.session.add(service)

    db.session.commit()

    print("Каталог услуг успешно заполнен.")
@app.route("/")
def index():
    return "<h1>Домовой</h1><p>Сервис вызова сантехника и электрика</p>"


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)