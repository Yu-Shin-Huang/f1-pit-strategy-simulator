"""Conservative classification; absence of HTTP evidence never permits retry."""
import re


class ProviderFailure(RuntimeError):
    def __init__(self, message, diagnostics=None):
        super().__init__(message)
        self.diagnostics = diagnostics or {}


def sanitized(value):
    text = str(value)
    text = re.sub(r'(?i)Bearer\s+\S+|sk-[A-Za-z0-9_-]+', '[redacted]', text)
    return text[:2048]


def retry_delay(error, attempt):
    """Return bounded seconds for confirmed temporary HTTP errors, otherwise None."""
    info = getattr(error, 'diagnostics', {})
    description = ' '.join(str(info.get(key, '')) for key in ('error_code', 'error_type', 'body', 'stream_error')) + str(error)
    if any(word in description.lower() for word in ('policy', 'flagged', 'content_filter', 'authentication', 'invalid_api_key', 'insufficient_quota')):
        return None
    if info.get('http_status') not in (429, 500, 502, 503, 504):
        return None
    try:
        delay = float(info.get('retry_after_seconds', 2 ** attempt))
    except (ValueError, TypeError):
        delay = 2 ** attempt
    # A large Retry-After cannot safely be shortened: stop for later recovery.
    if not 0 <= delay <= 8:
        return None
    return max(.25, delay)
