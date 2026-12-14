import re
import secrets
import unicodedata


def short_id(nbytes: int = 3) -> str:
    return secrets.token_hex(nbytes)


def slugify(value: str, fallback: str = "project", max_length: int = 40) -> str:
    """ASCII slug; Vietnamese diacritics are folded (đ -> d)."""
    folded = unicodedata.normalize("NFD", value.replace("đ", "d").replace("Đ", "D"))
    ascii_text = "".join(c for c in folded if unicodedata.category(c) != "Mn")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")[:max_length].strip("-")
    return slug or fallback
