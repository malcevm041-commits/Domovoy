import re
import click

from flask import (
    Blueprint, render_template, request, redirect,
    url_for, flash, g, abort
)

from sqlalchemy import update, select
from sqlalchemy.exc import IntegrityError
from cryptography.fernet import InvalidToken

from models import db, Account, Ticket, Service, Audit
from auth import allowed, audit, hasher
from crypto_utils import decrypt_data


staff = Blueprint("staff", __name__)

TRADES = ["Сантехник", "Электрик"]


@staff.cli.command("create-worker")
def create_worker():

    name = click.prompt("Логин мастера").strip().lower()

    if not re.fullmatch(r"[a-zа-яё0-9_-]{3,32}", name):
        raise click.ClickException("Некорректный логин.")

    trade = click.prompt(
        "Специализация",
        type=click.Choice(TRADES)
    )

    password = click.prompt(
        "Пароль мастера",
        hide_input=True,
        confirmation_prompt=True
    )

    if not 10 <= len(password) <= 128:
        raise click.ClickException(
            "Пароль: от 10 до 128 символов."
        )

    account = Account(
        name=name,
        password=hasher.hash(password),
        role="worker",
        trade=trade
    )

    try:

        db.session.add(account)

        db.session.add(
            Audit(event="Создание аккаунта мастера")
        )

        db.session.commit()

    except IntegrityError:

        db.session.rollback()

        raise click.ClickException("Логин уже занят.")

    click.echo("Аккаунт мастера успешно создан.")


@staff.get("/work")
@allowed("worker")
def work():

    if g.user.trade not in TRADES:
        abort(403)

    view = request.args.get("view", "available")
    page = request.args.get("page", 1, type=int)

    if (
        view not in ("available", "assigned")
        or not 1 <= page <= 100000
    ):
        abort(404)

    query = Ticket.query.filter_by(demo=False)

    if view == "available":

        query = query.join(Service).filter(
            Service.trade == g.user.trade,
            Ticket.status == "Новая",
            Ticket.worker.is_(None)
        ).order_by(
            Ticket.created,
            Ticket.id
        )

    else:

        query = query.filter(
            Ticket.worker == g.user.id
        ).order_by(
            Ticket.created.desc(),
            Ticket.id.desc()
        )

    pagination = query.paginate(
        page=page,
        per_page=20,
        error_out=False
    )

    return render_template(
        "worker.html",
        mode="list",
        view=view,
        pagination=pagination
    )


@staff.post("/work/<int:ticket_id>/take")
@allowed("worker")
def take_ticket(ticket_id):

    if g.user.trade not in TRADES:
        abort(403)

    if not 1 <= ticket_id <= 2147483647:
        abort(404)

    services = select(Service.id).where(
        Service.trade == g.user.trade
    )

    result = db.session.execute(
        update(Ticket).where(
            Ticket.id == ticket_id,
            Ticket.demo.is_(False),
            Ticket.worker.is_(None),
            Ticket.status == "Новая",
            Ticket.service_id.in_(services)
        ).values(
            worker=g.user.id,
            status="В работе",
            version=Ticket.version + 1
        ).execution_options(
            synchronize_session=False
        )
    )

    if result.rowcount != 1:

        db.session.rollback()

        audit("Отказ в принятии заявки", ticket_id)

        db.session.commit()

        flash("Заявка недоступна для принятия.")

        return redirect(url_for("staff.work"))

    audit("Мастер принял заявку", ticket_id)

    db.session.commit()

    return redirect(url_for(
        "staff.work_detail",
        ticket_id=ticket_id
    ))


@staff.get("/work/<int:ticket_id>")
@allowed("worker")
def work_detail(ticket_id):

    if not 1 <= ticket_id <= 2147483647:
        abort(404)

    ticket = Ticket.query.filter_by(
        id=ticket_id,
        worker=g.user.id,
        demo=False
    ).first()

    if ticket is None:

        audit("Отказ в доступе мастера", ticket_id)

        db.session.commit()

        abort(404)

    data = None

    if ticket.status == "В работе":

        try:

            data = decrypt_data(ticket.private)

        except (InvalidToken, ValueError):

            abort(503)

        if (
            not isinstance(data, dict)
            or data.get("owner") != ticket.owner
        ):
            abort(503)

    return render_template(
        "worker.html",
        mode="detail",
        ticket=ticket,
        data=data
    )


@staff.post("/work/<int:ticket_id>/complete")
@allowed("worker")
def complete_ticket(ticket_id):

    if not 1 <= ticket_id <= 2147483647:
        abort(404)

    result = db.session.execute(
        update(Ticket).where(
            Ticket.id == ticket_id,
            Ticket.worker == g.user.id,
            Ticket.demo.is_(False),
            Ticket.status == "В работе"
        ).values(
            status="Выполнена",
            version=Ticket.version + 1
        ).execution_options(
            synchronize_session=False
        )
    )

    if result.rowcount != 1:

        db.session.rollback()

        audit("Отказ в завершении заявки", ticket_id)

        db.session.commit()

        abort(403)

    audit("Мастер завершил заявку", ticket_id)

    db.session.commit()

    flash("Заявка успешно выполнена.")

    return redirect(url_for(
        "staff.work_detail",
        ticket_id=ticket_id
    ))