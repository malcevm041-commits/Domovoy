import hashlib
import secrets
import re

from datetime import timedelta
from functools import wraps

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from cryptography.fernet import InvalidToken

from flask import (
    Blueprint, render_template, request,
    redirect, session, flash, g, abort
)

from sqlalchemy.exc import IntegrityError

from models import db, Account, Login, Audit, now
from crypto_utils import encrypt_data, decrypt_data

auth = Blueprint("auth", __name__)
hasher = PasswordHasher()

roles = {
    "client": "Клиент",
    "worker": "Мастер",
    "admin": "Администратор"
}


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def audit(event, ticket=None):
    db.session.add(Audit(
        actor=g.user.id if g.user else None,
        event=event,
        ticket=ticket
    ))


def read_profile():
    first_name = request.form.get("first_name", "").strip()
    last_name = request.form.get("last_name", "").strip()

    for value in (first_name, last_name):
        if not 1 <= len(value) <= 60:
            return None

        if not re.fullmatch(r"[^\W\d_]+(?:[ '’-][^\W\d_]+)*", value):
            return None

    return {
        "first_name": first_name,
        "last_name": last_name
    }


def start_session(user):
    token = secrets.token_urlsafe(32)

    record = Login(
        digest=digest(token),
        account_id=user.id,
        expires=now() + timedelta(hours=2)
    )

    g.user = user

    db.session.add(record)
    audit("Успешный вход")
    db.session.commit()

    session.clear()
    session.permanent = True
    session["sid"] = token


@auth.before_app_request
def identify():
    g.user = None
    g.login = None

    token = session.get("sid")

    if token:
        record = db.session.get(Login, digest(token))

        if record and record.expires > now():
            g.login = record
            g.user = record.account
        else:
            session.clear()


def allowed(*groups):
    def decorate(function):
        @wraps(function)
        def wrapper(*args, **kwargs):

            if not g.user or g.user.role not in groups:
                abort(403)

            return function(*args, **kwargs)

        return wrapper

    return decorate


@auth.route("/register", methods=["GET", "POST"])
def register():

    if g.user:
        return redirect("/")

    if request.method == "POST":

        name = request.form.get("name", "").strip().lower()
        password = request.form.get("password", "")
        profile = read_profile()

        if not profile:
            flash("Укажи корректные имя и фамилию (до 60 символов).")
            return redirect("/register")

        if not re.fullmatch(r"[a-zа-яё0-9_-]{3,32}", name):
            flash("Логин должен содержать от 3 до 32 символов: буквы, цифры, дефис или подчёркивание.")
            return redirect("/register")

        if not 10 <= len(password) <= 128:
            flash("Пароль должен содержать от 10 до 128 символов.")
            return redirect("/register")

        if Account.query.filter_by(name=name).first():
            flash("Логин уже занят.")
            return redirect("/register")

        user = Account(
            name=name,
            profile=encrypt_data(profile),
            password=hasher.hash(password),
            role="client"
        )

        try:
            db.session.add(user)
            db.session.flush()

            g.user = user
            audit("Регистрация")

            start_session(user)

        except IntegrityError:
            db.session.rollback()
            g.user = None
            flash("Логин уже занят.")
            return redirect("/register")

        return redirect("/")

    return render_template("auth.html", mode="register")


@auth.route("/login", methods=["GET", "POST"])
def login():

    if g.user:
        return redirect("/")

    if request.method == "POST":

        name = request.form.get("name", "").strip().lower()
        password = request.form.get("password", "")

        user = Account.query.filter_by(name=name).first()
        valid = False

        if user and user.role in roles and 10 <= len(password) <= 128:
            try:
                valid = hasher.verify(user.password, password)
            except VerificationError:
                pass

        if not valid:
            audit("Неудачная попытка входа")
            db.session.commit()

            flash("Неверный логин или пароль.")
            return redirect("/login")

        start_session(user)

        return redirect("/")

    return render_template("auth.html", mode="login")


@auth.get("/desk")
@allowed("client", "worker", "admin")
def desk():

    profile = None

    if g.user.profile is not None:
        try:
            profile = decrypt_data(g.user.profile)
        except (InvalidToken, ValueError):
            abort(503)

    return render_template(
        "auth.html",
        mode="desk",
        role=roles[g.user.role],
        profile=profile
    )


@auth.post("/profile")
@allowed("client", "worker", "admin")
def complete_profile():

    if g.user.profile is not None:
        abort(403)

    profile = read_profile()

    if not profile:
        flash("Укажи корректные имя и фамилию (до 60 символов).")
        return redirect("/desk")

    g.user.profile = encrypt_data(profile)

    audit("Заполнен профиль")
    db.session.commit()

    flash("Имя и фамилия сохранены.")

    return redirect("/desk")


@auth.post("/logout")
@allowed("client", "worker", "admin")
def logout():

    audit("Выход из аккаунта")

    db.session.delete(g.login)
    db.session.commit()

    session.clear()

    return redirect("/")