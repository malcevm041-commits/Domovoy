import os
import json

from cryptography.fernet import Fernet


def encrypt_data(data):
    cipher = Fernet(os.environ["FIELD_KEY"].encode())

    raw_data = json.dumps(
        data,
        ensure_ascii=False
    ).encode("utf-8")

    return cipher.encrypt(raw_data)


def decrypt_data(encrypted_data):
    cipher = Fernet(os.environ["FIELD_KEY"].encode())

    return json.loads(
        cipher.decrypt(encrypted_data).decode("utf-8")
    )