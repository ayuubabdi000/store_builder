"""Chooses the mail service from the settings."""

from pathlib import Path

from store_builder.core.config import Settings
from store_builder.mail.base import Mail
from store_builder.mail.lettr import LettrMail
from store_builder.mail.pretend import PretendMail
from store_builder.mail.smtp import SmtpMail


def open_mail(settings: Settings) -> Mail | None:
    if problem := settings.mail_problem():
        raise ValueError(problem)
    if settings.mail_provider == "pretend":
        return PretendMail(Path(settings.mail_folder))
    if settings.mail_provider == "lettr":
        return LettrMail(settings.lettr_key.get_secret_value(), settings.mail_from)
    if settings.mail_provider == "smtp":
        return SmtpMail(
            settings.mail_host,
            settings.mail_port,
            settings.mail_user,
            settings.mail_password.get_secret_value(),
            settings.mail_from,
        )
    return None
