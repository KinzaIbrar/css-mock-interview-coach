"""Pluggable delivery for password-reset links (backend.md §1). No real email service exists yet, so:
- development: the link is logged (and also returned directly in the API response -- see
  app.schemas.auth.ForgotPasswordResponse.dev_reset_token), purely so the flow is testable locally.
- anything else (including production): nothing is sent. The reset token is still created and stored
  server-side, ready for a real sender to be plugged in later without any other change.
"""

import logging
from typing import Protocol

logger = logging.getLogger("app.auth")


class PasswordResetSender(Protocol):
    def send(self, email: str, reset_link: str) -> None: ...


class LoggingPasswordResetSender:
    """DEV ONLY: logs the raw link. Never used outside app_env == 'development'."""

    def send(self, email: str, reset_link: str) -> None:
        logger.info("DEV ONLY password reset link for %s: %s", email, reset_link)


class NoOpPasswordResetSender:
    def send(self, email: str, reset_link: str) -> None:
        pass


def get_password_reset_sender(app_env: str) -> PasswordResetSender:
    if app_env == "development":
        return LoggingPasswordResetSender()
    return NoOpPasswordResetSender()
