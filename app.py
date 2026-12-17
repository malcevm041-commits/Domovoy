import os

from dotenv import load_dotenv
from flask import Flask
from flask_sqlalchemy import SQLAlchemy

load_dotenv()

app = Flask(__name__)

app.config["SECRET_KEY"] = os.environ["SECRET_KEY"]
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ["DATABASE_URL"]
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "hide_parameters": True
}

db = SQLAlchemy(app)


@app.route("/")
def index():
    return "<h1>Домовой</h1><p>Сервис вызова сантехника и электрика</p>"


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)