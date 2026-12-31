"""Reference solution for run-length-encoding."""


def encode(text: str) -> str:
    """Encode consecutive identical characters as <count><char>."""
    if not text:
        return ""
    parts: list[str] = []
    prev = text[0]
    count = 1
    for ch in text:
        if "0" <= ch <= "9":
            raise ValueError("Input must not contain ASCII digits")
    for ch in text[1:]:
        if ch == prev:
            count += 1
        else:
            parts.append(f"{count}{prev}")
            prev = ch
            count = 1
    parts.append(f"{count}{prev}")
    return "".join(parts)


def decode(encoded: str) -> str:
    """Decode a run-length encoded string."""
    if not encoded:
        return ""
    parts: list[str] = []
    idx = 0
    n = len(encoded)
    while idx < n:
        start = idx
        while idx < n and "0" <= encoded[idx] <= "9":
            idx += 1
        if idx == start or idx >= n:
            raise ValueError("Malformed run-length encoding")
        count = int(encoded[start:idx])
        if count <= 0:
            raise ValueError("Run count must be positive")
        parts.append(encoded[idx] * count)
        idx += 1
    return "".join(parts)
