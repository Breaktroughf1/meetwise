"""HTTP Range header parsing for media playback (RFC 9110 §14), single byte ranges only."""


class Unsatisfiable(Exception):
    """The range does not overlap the file: answer 416."""


def parse_byte_range(header: str | None, size: int) -> tuple[int, int] | None:
    """Return (start, end) inclusive for a single `bytes=` range, or None to send the whole file
    (no header, another unit, several ranges or a malformed value). Raises Unsatisfiable when
    the range starts past the end of the file."""
    if not header or size <= 0:
        return None
    unit, _, spec = header.partition("=")
    if unit.strip().lower() != "bytes" or "," in spec:
        return None
    first, sep, last = spec.strip().partition("-")
    if not sep:
        return None
    try:
        if not first.strip():  # suffix range: the last N bytes
            n = int(last)
            if n <= 0:
                raise Unsatisfiable
            return max(size - n, 0), size - 1
        start = int(first)
        end = int(last) if last.strip() else size - 1
    except ValueError:
        return None
    if start < 0:
        return None
    if start >= size:
        raise Unsatisfiable
    if end < start:
        return None
    return start, min(end, size - 1)
