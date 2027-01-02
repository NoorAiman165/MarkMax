"""Password hashing and account validation for MarkMax."""
import base64
import binascii
import hashlib
import hmac
import re
import secrets

PASSWORD_ITERATIONS = 600_000
MAX_PASSWORD_LENGTH = 256
_EMAIL_PATTERN = re.compile(r"[^@\s]{1,64}@[^@\s.]+(?:\.[^@\s.]+)+")


def normalize_email(email):
    return email.strip().casefold()


def validate_registration(name, email, password, confirmation):
    if not name.strip() or len(name.strip()) > 120:
        return "Enter a name between 1 and 120 characters."
    normalized_email = normalize_email(email)
    if len(normalized_email) > 190 or not _EMAIL_PATTERN.fullmatch(normalized_email):
        return "Enter a valid email address."
    if len(password) < 8:
        return "Use a password with at least 8 characters."
    if len(password) > MAX_PASSWORD_LENGTH:
        return f"Use a password with no more than {MAX_PASSWORD_LENGTH} characters."
    if password != confirmation:
        return "The passwords do not match."
    return None


def _encode_bytes(value):
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def hash_password(password):
    if not isinstance(password, str) or not 8 <= len(password) <= MAX_PASSWORD_LENGTH:
        raise ValueError("Password must be between 8 and 256 characters.")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS
    )
    return f"pbkdf2_sha256${PASSWORD_ITERATIONS}${_encode_bytes(salt)}${_encode_bytes(digest)}"


DUMMY_PASSWORD_HASH = (
    f"pbkdf2_sha256${PASSWORD_ITERATIONS}$"
    f"{_encode_bytes(bytes(16))}${_encode_bytes(bytes(32))}"
)


def verify_password(password, encoded):
    if not isinstance(password, str) or len(password) > MAX_PASSWORD_LENGTH:
        return False
    try:
        algorithm, rounds_text, salt_text, digest_text = encoded.split("$")
        rounds = int(rounds_text)
        if algorithm != "pbkdf2_sha256" or not 100_000 <= rounds <= 2_000_000:
            return False
        salt = base64.b64decode(
            salt_text + "=" * (-len(salt_text) % 4), altchars=b"-_", validate=True
        )
        expected = base64.b64decode(
            digest_text + "=" * (-len(digest_text) % 4), altchars=b"-_", validate=True
        )
        if len(salt) != 16 or len(expected) != 32:
            return False
    except (AttributeError, TypeError, ValueError, binascii.Error):
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, rounds)
    return hmac.compare_digest(actual, expected)
