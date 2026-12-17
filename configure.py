from pathlib import Path
from getpass import getpass
import secrets

from cryptography.fernet import Fernet
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

config = Path(__file__).with_name(".env")

if config.exists():
    raise SystemExit("Файл .env уже существует.")

password = getpass("Введите пароль пользователя domovoy_app: ")

database_url = URL.create(
    drivername="postgresql+psycopg2",
    username="domovoy_app",
    password=password,
    host="127.0.0.1",
    port=12345,
    database="domovoy"
)

engine = create_engine(database_url, hide_parameters=True)

with engine.connect() as connection:
    connection.execute(text("SELECT 1"))

secret_key = secrets.token_hex(32)
field_key = Fernet.generate_key().decode()

with config.open("x", encoding="utf-8") as file:
    file.write(f"SECRET_KEY={secret_key}\n")
    file.write(f"FIELD_KEY={field_key}\n")
    file.write(
        f"DATABASE_URL={database_url.render_as_string(hide_password=False)}\n"
    )

print("Подключение к PostgreSQL успешно.")
print("Файл .env создан.")