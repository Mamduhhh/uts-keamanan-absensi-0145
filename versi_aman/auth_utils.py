import bcrypt


def hash_password(password: str) -> str:
    """Mengubah password teks asli menjadi hash bcrypt dengan salt unik."""
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    """Membandingkan password input dengan hash bcrypt yang tersimpan."""
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))