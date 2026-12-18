from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Account(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(32), unique=True, nullable=False)
    profile = db.Column(db.LargeBinary, nullable=True)
    password = db.Column(db.Text, nullable=False)
    role = db.Column(db.String(16), nullable=False, default="client")
    trade = db.Column(db.String(24))


class Service(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    trade = db.Column(db.String(24), nullable=False)
    title = db.Column(db.String(100), unique=True, nullable=False)
    price = db.Column(db.Integer, nullable=False)


class Ticket(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    created = db.Column(db.DateTime, default=now, nullable=False)

    owner = db.Column(
        db.ForeignKey("account.id"), nullable=False, index=True
    )

    worker = db.Column(
        db.ForeignKey("account.id"), index=True
    )

    service_id = db.Column(
        db.ForeignKey("service.id"), nullable=False
    )

    service = db.relationship(Service)

    status = db.Column(
        db.String(24), default="Новая", nullable=False, index=True
    )

    private = db.Column(db.LargeBinary, nullable=False)
    demo = db.Column(db.Boolean, nullable=False, default=False)

    version = db.Column(db.Integer, nullable=False)
    __mapper_args__ = {"version_id_col": version}


class Review(db.Model):
    ticket_id = db.Column(
        db.ForeignKey("ticket.id"), primary_key=True
    )

    ticket = db.relationship(
        Ticket, backref=db.backref("review", uselist=False)
    )

    score = db.Column(
        db.Integer,
        db.CheckConstraint("score BETWEEN 1 AND 5"),
        nullable=False
    )

    body = db.Column(db.String(600), nullable=False)

    state = db.Column(
        db.String(24), default="На проверке", nullable=False
    )

    version = db.Column(db.Integer, nullable=False)
    __mapper_args__ = {"version_id_col": version}


class Login(db.Model):
    digest = db.Column(db.String(64), primary_key=True)
    account_id = db.Column(
        db.ForeignKey("account.id"), nullable=False
    )

    account = db.relationship(Account)
    expires = db.Column(db.DateTime, nullable=False)


class Audit(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    at = db.Column(db.DateTime, default=now, nullable=False)
    actor = db.Column(db.ForeignKey("account.id"))
    event = db.Column(db.String(80), nullable=False)
    ticket = db.Column(db.Integer)