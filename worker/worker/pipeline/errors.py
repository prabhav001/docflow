class PermanentError(Exception):
    """Retrying cannot help. ``code`` is stored on the document and shown to the user."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class LeaseLost(Exception):
    """Another worker took over this document: discard our result."""
