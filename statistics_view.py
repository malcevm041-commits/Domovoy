from flask import Blueprint, render_template, request, abort
from sqlalchemy import func

from models import db, Ticket, Service, Account
from auth import allowed

statistics = Blueprint("statistics", __name__)


@statistics.get("/statistics")
@allowed("admin")
def dashboard():

    scope = request.args.get("scope", "demo")

    if scope not in ("demo", "real"):
        abort(400)

    condition = Ticket.demo.is_(scope == "demo")

    total = Ticket.query.filter(condition).count()

    completed = Ticket.query.filter(
        condition,
        Ticket.status == "Выполнена"
    ).count()

    active = Ticket.query.filter(
        condition,
        Ticket.status == "В работе"
    ).count()

    new = Ticket.query.filter(
        condition,
        Ticket.status == "Новая"
    ).count()

    clients = Account.query.filter_by(role="client").count()
    workers = Account.query.filter_by(role="worker").count()

    percent = round(completed / total * 100, 1) if total else 0

    services = (
        db.session.query(
            Service.title,
            func.count(Ticket.id).label("amount")
        )
        .join(Ticket, Ticket.service_id == Service.id)
        .filter(condition)
        .group_by(Service.id, Service.title)
        .order_by(func.count(Ticket.id).desc())
        .all()
    )

    month = func.date_trunc("month", Ticket.created)

    months = (
        db.session.query(
            month.label("month"),
            func.count(Ticket.id).label("amount")
        )
        .filter(condition)
        .group_by(month)
        .order_by(month)
        .all()
    )

    max_service = max(
        (row.amount for row in services),
        default=1
    )

    max_month = max(
        (row.amount for row in months),
        default=1
    )

    return render_template(
        "statistics.html",
        scope=scope,
        total=total,
        completed=completed,
        active=active,
        new=new,
        clients=clients,
        workers=workers,
        percent=percent,
        services=services,
        months=months,
        max_service=max_service,
        max_month=max_month
    )