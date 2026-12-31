"""Reference solution for text-justify."""


def justify_text(text: str, width: int) -> list[str]:
    """Format text into full-justified lines of the given width."""
    if width <= 0:
        raise ValueError("width must be positive")
    words = text.split()
    if not words:
        return []

    lines: list[list[str]] = []
    current: list[str] = []
    cur_len = 0
    for word in words:
        needed = len(word) if not current else cur_len + 1 + len(word)
        if current and needed > width:
            lines.append(current)
            current = [word]
            cur_len = len(word)
        else:
            current.append(word)
            cur_len = needed
    lines.append(current)

    result: list[str] = []
    for line in lines[:-1]:
        if len(line) == 1:
            result.append(line[0].ljust(width))
            continue
        gaps = len(line) - 1
        total_spaces = width - sum(len(w) for w in line)
        base, extra = divmod(total_spaces, gaps)
        parts: list[str] = []
        for idx, word in enumerate(line[:-1]):
            parts.append(word)
            parts.append(" " * (base + (1 if idx < extra else 0)))
        parts.append(line[-1])
        result.append("".join(parts))

    last = " ".join(lines[-1])
    result.append(last.ljust(width))
    return result
