"""What a password must be, wherever one is set: the rule of the request
models and of the scripts that write a password straight to the database.

Kept free of the app's other imports on purpose: the seed scripts refuse a
weak password before they touch the app config.
"""

MIN_PASSWORD_LENGTH = 8
PASSWORD_MAX_LENGTH = 128


def passwort_regel(value: str) -> str:
    """The documented rule (docs/compliance/anhaenge/datenschutz_massnahmen.md,
    Passwort-Richtlinien): letters AND numbers. Length alone let "12345678"
    and "password" through every route that sets a password."""
    if not any(zeichen.isalpha() for zeichen in value) or not any(
        zeichen.isdecimal() for zeichen in value
    ):
        raise ValueError("Das Passwort muss Buchstaben und Zahlen enthalten")
    return value
