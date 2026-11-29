import os
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


def _get_key() -> bytes:
    key_hex = os.environ.get("APP_KEY")
    if not key_hex:
        raise RuntimeError("APP_KEY tidak ditemukan di berkas .env")
    return bytes.fromhex(key_hex)


def encrypt_data(plaintext: str) -> str:
    """Enkripsi teks menggunakan AES-GCM 256-bit dengan nonce 12 byte acak baru."""
    key = _get_key()
    nonce = os.urandom(12)  # Nonce baru di setiap enkripsi
    ct = AESGCM(key).encrypt(nonce, (plaintext or "").encode("utf-8"), None)
    return (nonce + ct).hex()


def decrypt_data(stored_hex: str) -> str:
    """Dekripsi data (nonce 12 byte + ciphertext) kembali menjadi teks asli."""
    if not stored_hex:
        return ""
    try:
        key = _get_key()
        raw = bytes.fromhex(stored_hex)
        nonce, ct = raw[:12], raw[12:]
        return AESGCM(key).decrypt(nonce, ct, None).decode("utf-8")
    except (ValueError, InvalidTag):
        return "[Data terenkripsi tidak dapat didekripsi]"