"""The one error the core raises for a job it will not make."""


class JobRefused(Exception):
    """A job that would be unsafe or would not fit. `reason` is shown to the user as written."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason
