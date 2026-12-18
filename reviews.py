import re
import click

from flask import (
    Blueprint, render_template, request, redirect,
    url_for, flash, g, abort
)

from sqlalchemy import update, select
from sqlalchemy.exc import IntegrityError

from models import db, Account, Ticket, Review, Audit
from auth import allowed, audit, hasher


reviews = Blueprint("reviews", __name__)

STATES = {
    "pending": "На проверке",
    "approved": "Опубликован",
    "rejected": "Отклонён"
}


@reviews.cli.command("create-admin")
def create_admin():

    name = click.prompt(
        "Логин администратора"
    ).strip().lower()

    if not re.fullmatch(r"[a-zа-яё0-9_-]{3,32}", name):
        raise click.ClickException("Некорректный логин.")

    password = click.prompt(
        "Пароль администратора",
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
        role="admin"
    )

    try:

        db.session.add(account)

        db.session.add(
            Audit(event="Создание администратора")
        )

        db.session.commit()

    except IntegrityError:

        db.session.rollback()

        raise click.ClickException("Логин уже занят.")

    click.echo("Администратор успешно создан.")


def page_number():

    page = request.args.get("page", 1, type=int)

    if not 1 <= page <= 100000:
        abort(404)

    return page


@reviews.get("/reviews")
def public_reviews():

    pagination = Review.query.join(Ticket).filter(
        Ticket.demo.is_(False),
        Ticket.status == "Выполнена",
        Review.state == STATES["approved"]
    ).order_by(
        Review.ticket_id.desc()
    ).paginate(
        page=page_number(),
        per_page=20,
        error_out=False
    )

    return render_template(
        "reviews.html",
        mode="public",
        pagination=pagination
    )


@reviews.route("/reviews/new/<int:ticket_id>",
               methods=["GET", "POST"])
@allowed("client")
def create_review(ticket_id):

    if not 1 <= ticket_id <= 2147483647:
        abort(404)

    ticket = Ticket.query.filter_by(
        id=ticket_id,
        owner=g.user.id,
        status="Выполнена",
        demo=False
    ).first()

    if ticket is None:

        audit("Отказ в создании отзыва", ticket_id)

        db.session.commit()

        abort(404)

    existing = db.session.get(Review, ticket_id)

    score = 5
    body = ""
    error = None

    if request.method == "POST":

        if existing is not None:
            abort(403)

        score = request.form.get("score", type=int)

        body = request.form.get("body", "").strip()

        if score not in (1, 2, 3, 4, 5):

            error = "Выберите оценку от 1 до 5."

        elif not 5 <= len(body) <= 600 or "\x00" in body:

            error = "Отзыв должен содержать от 5 до 600 символов."

        else:

            review = Review(
                ticket_id=ticket.id,
                score=score,
                body=body,
                state=STATES["pending"]
            )

            try:

                db.session.add(review)

                audit("Создание отзыва", ticket.id)

                db.session.commit()

            except IntegrityError:

                db.session.rollback()

                flash("Не удалось сохранить отзыв. Проверьте его статус.")

                return redirect(url_for(
                    "reviews.create_review",
                    ticket_id=ticket_id
                ))

            flash("Отзыв отправлен на модерацию.")

            return redirect(url_for(
                "reviews.create_review",
                ticket_id=ticket_id
            ))

    return render_template(
        "reviews.html",
        mode="new",
        ticket=ticket,
        existing=existing,
        score=score,
        body=body,
        error=error
    ), 400 if error else 200


@reviews.get("/moderation")
@allowed("admin")
def moderation():

    state = request.args.get("state", "pending")

    if state not in STATES:
        abort(404)

    pagination = Review.query.join(Ticket).filter(
        Ticket.demo.is_(False),
        Ticket.status == "Выполнена",
        Review.state == STATES[state]
    ).order_by(
        Review.ticket_id.desc()
    ).paginate(
        page=page_number(),
        per_page=20,
        error_out=False
    )

    return render_template(
        "reviews.html",
        mode="admin",
        state=state,
        pagination=pagination
    )


@reviews.post("/moderation/<int:ticket_id>")
@allowed("admin")
def moderate_review(ticket_id):

    if not 1 <= ticket_id <= 2147483647:
        abort(404)

    decision = request.form.get("decision")

    if decision not in ("approved", "rejected"):
        abort(400)

    eligible = select(Ticket.id).where(
        Ticket.demo.is_(False),
        Ticket.status == "Выполнена"
    )

    result = db.session.execute(
        update(Review).where(
            Review.ticket_id == ticket_id,
            Review.ticket_id.in_(eligible),
            Review.state == STATES["pending"]
        ).values(
            state=STATES[decision],
            version=Review.version + 1
        ).execution_options(
            synchronize_session=False
        )
    )

    if result.rowcount != 1:

        db.session.rollback()

        audit("Отказ в модерации отзыва", ticket_id)

        db.session.commit()

        abort(404)

    audit(
        "Модерация: " + STATES[decision],
        ticket_id
    )

    db.session.commit()

    flash("Решение сохранено.")

    return redirect(url_for("reviews.moderation"))