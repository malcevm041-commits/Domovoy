from pathlib import Path
from datetime import datetime, timedelta, timezone
from ipaddress import ip_address

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID

folder = Path(__file__).parent / "certs"

if folder.exists() and any(folder.iterdir()):
    raise SystemExit("Сертификаты уже существуют.")

folder.mkdir(exist_ok=True)

now = datetime.now(timezone.utc)

# Создание локального центра сертификации
root_key = rsa.generate_private_key(
    public_exponent=65537,
    key_size=3072
)

root_name = x509.Name([
    x509.NameAttribute(NameOID.COMMON_NAME, "Domovoy Local CA")
])

root_cert = (
    x509.CertificateBuilder()
    .subject_name(root_name)
    .issuer_name(root_name)
    .public_key(root_key.public_key())
    .serial_number(x509.random_serial_number())
    .not_valid_before(now - timedelta(days=1))
    .not_valid_after(now + timedelta(days=365))
    .add_extension(
        x509.BasicConstraints(ca=True, path_length=0),
        critical=True
    )
    .add_extension(
        x509.KeyUsage(
            digital_signature=False,
            content_commitment=False,
            key_encipherment=False,
            data_encipherment=False,
            key_agreement=False,
            key_cert_sign=True,
            crl_sign=True,
            encipher_only=False,
            decipher_only=False
        ),
        critical=True
    )
    .add_extension(
        x509.SubjectKeyIdentifier.from_public_key(
            root_key.public_key()
        ),
        critical=False
    )
    .sign(root_key, hashes.SHA256())
)

# Создание сертификата сервера
server_key = rsa.generate_private_key(
    public_exponent=65537,
    key_size=2048
)

server_name = x509.Name([
    x509.NameAttribute(NameOID.COMMON_NAME, "localhost")
])

server_cert = (
    x509.CertificateBuilder()
    .subject_name(server_name)
    .issuer_name(root_name)
    .public_key(server_key.public_key())
    .serial_number(x509.random_serial_number())
    .not_valid_before(now - timedelta(days=1))
    .not_valid_after(now + timedelta(days=180))
    .add_extension(
        x509.BasicConstraints(ca=False, path_length=None),
        critical=True
    )
    .add_extension(
        x509.SubjectAlternativeName([
            x509.DNSName("localhost"),
            x509.IPAddress(ip_address("127.0.0.1"))
        ]),
        critical=False
    )
    .add_extension(
        x509.ExtendedKeyUsage([
            ExtendedKeyUsageOID.SERVER_AUTH
        ]),
        critical=False
    )
    .add_extension(
        x509.AuthorityKeyIdentifier.from_issuer_public_key(
            root_key.public_key()
        ),
        critical=False
    )
    .sign(root_key, hashes.SHA256())
)

# Сохраняем сертификаты и ключ сервера
(folder / "root.cer").write_bytes(
    root_cert.public_bytes(serialization.Encoding.DER)
)

(folder / "server.pem").write_bytes(
    server_cert.public_bytes(serialization.Encoding.PEM)
)

(folder / "server-key.pem").write_bytes(
    server_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption()
    )
)

# Приватный ключ центра сертификации не сохраняем.

print("Сертификаты успешно созданы.")
print("Папка:", folder)
print("Отпечаток корневого сертификата:")
print(root_cert.fingerprint(hashes.SHA1()).hex().upper())