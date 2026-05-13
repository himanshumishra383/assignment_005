import hashlib


def md5_hash(text: str) -> str:
    return hashlib.md5(text.encode()).hexdigest()


def format_timestamp(seconds: float) -> str:
    """Convert float seconds to mm:ss string."""
    m = int(seconds // 60)
    s = int(seconds % 60)
    return f"{m}:{s:02d}"
