import csv
import random
import secrets
from datetime import timedelta
from pathlib import Path

from argon2 import PasswordHasher

from app import app
from models import db, Account, Service, Ticket, now
from crypto_utils import encrypt_data

TARGET = 5000
OUTPUT = Path(__file__).with_name("analytics_demo.csv")


def demo_account(login):
    account = Account.query.filter_by(name=login).first()

    if account is not None:
        if account.role != "demo":
            raise RuntimeError("Учебный логин занят: " + login)
        return account

    account = Account(
        name=login,
        password=PasswordHasher().hash(
            secrets.token_urlsafe(32)
        ),
        role="demo"
    )

    db.session.add(account)
    db.session.flush()

    return account


def main():
    with app.app_context():

        services = Service.query.order_by(Service.id).all()

        if not services:
            print("Сначала заполни каталог услуг.")
            return

        existing = Ticket.query.filter_by(demo=True).count()
        missing = max(0, TARGET - existing)

        if missing:
            owner = demo_account("__demo_customer__")
            worker = demo_account("__demo_worker__")

            rng = random.Random(42)
            current = now()

            for _ in range(missing):

                service = rng.choice(services)

                status = rng.choices(
                    ["Новая", "В работе", "Выполнена"],
                    weights=[15, 20, 65]
                )[0]

                ticket = Ticket(
                    created=current - timedelta(
                        days=rng.randint(0, 364),
                        seconds=rng.randint(0, 86399)
                    ),
                    owner=owner.id,
                    worker=worker.id if status != "Новая" else None,
                    service_id=service.id,
                    status=status,
                    demo=True,
                    private=encrypt_data({
                        "owner": owner.id,
                        "address": "Учебный адрес",
                        "phone": "0000000000",
                        "issue": "Тестовое описание"
                    })
                )

                db.session.add(ticket)

            db.session.commit()

        rows = (
            db.session.query(
                Ticket.created,
                Service.trade,
                Service.title,
                Ticket.status,
                Service.price
            )
            .join(Service, Ticket.service_id == Service.id)
            .filter(Ticket.demo.is_(True))
            .order_by(Ticket.created, Ticket.id)
            .all()
        )

        with OUTPUT.open(
            "w",
            encoding="utf-8-sig",
            newline=""
        ) as file:

            writer = csv.writer(file)

            writer.writerow([
                "ticket_number",
                "created_date",
                "trade",
                "service",
                "status",
                "price_rub",
                "completed_value_rub"
            ])

            for number, row in enumerate(rows, start=1):

                created, trade, title, status, price = row

                writer.writerow([
                    number,
                    created.date().isoformat(),
                    trade,
                    title,
                    status,
                    price,
                    price if status == "Выполнена" else 0
                ])

        print("Создано новых заявок:", missing)
        print("Всего учебных заявок:", len(rows))
        print("CSV-файл:", OUTPUT)


if __name__ == "__main__":
    main()