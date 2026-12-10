from cryptography.fernet import Fernet, InvalidToken
from app.config import ENCRYPTION_KEY


def _get_fernet() -> Fernet:
    return Fernet(ENCRYPTION_KEY.encode("utf-8"))


def encrypt_api_key(plain_key: str) -> str:
    return _get_fernet().encrypt(plain_key.strip().encode("utf-8")).decode("utf-8")


def decrypt_api_key(encrypted_key: str) -> str | None:
    try:
        return _get_fernet().decrypt(encrypted_key.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError):
        return None