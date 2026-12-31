"""Reference solution for csv-line-parser."""


def parse_csv_line(line: str) -> list[str]:
    """Parse one RFC-4180 style CSV line into a list of fields."""
    if line.endswith("\r\n"):
        line = line[:-2]
    elif line.endswith(("\n", "\r")):
        line = line[:-1]
    if not line:
        return [""]

    fields: list[str] = []
    idx = 0
    n = len(line)
    while True:
        if idx < n and line[idx] == '"':
            idx += 1
            buf: list[str] = []
            closed = False
            while idx < n:
                ch = line[idx]
                if ch == '"':
                    if idx + 1 < n and line[idx + 1] == '"':
                        buf.append('"')
                        idx += 2
                    else:
                        idx += 1
                        closed = True
                        break
                else:
                    buf.append(ch)
                    idx += 1
            if not closed:
                raise ValueError("Unclosed quoted field")
            fields.append("".join(buf))
            if idx == n:
                break
            if line[idx] != ",":
                raise ValueError("Unexpected character after closing quote")
            idx += 1
        else:
            start = idx
            while idx < n and line[idx] != ",":
                if line[idx] == '"':
                    raise ValueError("Unexpected quote in unquoted field")
                idx += 1
            fields.append(line[start:idx])
            if idx == n:
                break
            idx += 1
    return fields
