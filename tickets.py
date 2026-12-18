import re

from flask import (
    Blueprint, render_template, request,
    redirect, url_for, flash, g, abort
)
from cryptography.fernet import InvalidToken

from models import db, Service, Ticket
from auth import allowed, audit
from crypto_utils import encrypt_data, decrypt_data


tickets = Blueprint("tickets", __name__)


@tickets.route("/tickets/new", methods=["GET", "POST"])
@allowed("client")
def create_ticket():

    services = Service.query.order_by(
        Service.trade, Service.title
    ).all()

    selected_id = request.args.get("service_id", type=int)

    form = {"address": "", "phone": "", "issue": ""}
    error = None

    if request.method == "POST":

        selected_id = request.form.get(
            "service_id", type=int
        )

        form = {
            "address": request.form.get("address", "").strip(),
            "phone": request.form.get("phone", "").strip(),
            "issue": request.form.get("issue", "").strip()
        }

        service = next(
            (item for item in services if item.id == selected_id),
            None
        )

        phone = form["phone"]
        digits = re.sub(r"[^0-9]", "", phone)

        if service is None:
            error = "Выберите услугу из каталога."

        elif not 5 <= len(form["address"]) <= 250:
            error = "Укажите адрес длиной от 5 до 250 символов."

        elif not (
            re.fullmatch(r"\+?[0-9 ()-]{10,24}", phone)
            and 10 <= len(digits) <= 15
        ):
            error = "Укажите корректный номер телефона."

        elif not 5 <= len(form["issue"]) <= 1000:
            error = "Описание должно содержать от 5 до 1000 символов."

        if error is None:

            private_data = {
                "owner": g.user.id,
                **form
            }

            ticket = Ticket(
                owner=g.user.id,
                service_id=service.id,
                status="Новая",
                private=encrypt_data(private_data),
                demo=False
            )

            db.session.add(ticket)
            db.session.flush()

            audit("Создание заявки", ticket.id)

            db.session.commit()

            flash("Заявка успешно создана.")

            return redirect(url_for(
                "tickets.ticket_detail", ticket_id=ticket.id
            ))

    return render_template(
        "tickets.html",
        mode="new",
        services=services,
        selected_id=selected_id,
        form=form,
        error=error
    ), 400 if error else 200


@tickets.get("/tickets")
@allowed("client")
def my_tickets():

    page = request.args.get("page", 1, type=int)

    if not 1 <= page <= 100000:
        abort(404)

    pagination = Ticket.query.filter_by(
        owner=g.user.id,
        demo=False
    ).order_by(
        Ticket.created.desc(),
        Ticket.id.desc()
    ).paginate(
        page=page,
        per_page=20,
        error_out=False
    )

    return render_template(
        "tickets.html",
        mode="list",
        pagination=pagination
    )


@tickets.get("/tickets/<int:ticket_id>")
@allowed("client")
def ticket_detail(ticket_id):

    if not 1 <= ticket_id <= 2147483647:
        abort(404)

    ticket = Ticket.query.filter_by(
        id=ticket_id,
        owner=g.user.id,
        demo=False
    ).first()

    if ticket is None:

        audit("Отказ в доступе к заявке", ticket_id)
        db.session.commit()

        abort(404)

    try:
        private_data = decrypt_data(ticket.private)

    except (InvalidToken, ValueError):
        abort(503)

    if (
        not isinstance(private_data, dict)
        or private_data.get("owner") != ticket.owner
    ):
        abort(503)

    return render_template(
        "tickets.html",
        mode="detail",
        ticket=ticket,
        data=private_data
    )