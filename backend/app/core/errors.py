"""Typed domain errors.

Every error has a stable UPPER_SNAKE ``code``, an Uzbek user-facing ``message`` and an HTTP
status. The API maps them to ``{"detail": {"code": ..., "message": ...}}``; bot handlers map
them to a reply or an alert.
"""

from typing import ClassVar

from pydantic import BaseModel


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    detail: ErrorDetail


class DomainError(Exception):
    code: ClassVar[str] = "DOMAIN_ERROR"
    default_message: ClassVar[str] = "Xatolik yuz berdi. Birozdan soʻng qayta urinib koʻring."
    status_code: ClassVar[int] = 400

    def __init__(self, message: str | None = None, *, headers: dict[str, str] | None = None):
        self.message = message or self.default_message
        self.headers = headers
        super().__init__(self.message)

    def to_detail(self) -> dict[str, str]:
        return {"code": self.code, "message": self.message}


# --- generic ---------------------------------------------------------------------------


class NotFoundError(DomainError):
    code = "NOT_FOUND"
    default_message = "Topilmadi."
    status_code = 404


class ValidationFailedError(DomainError):
    code = "VALIDATION_ERROR"
    default_message = "Maʼlumotlar notoʻgʻri. Iltimos, tekshirib qayta yuboring."
    status_code = 422


class PhoneInvalidError(ValidationFailedError):
    code = "PHONE_INVALID"
    default_message = "Telefon raqam notoʻgʻri."


class RateLimitedError(DomainError):
    code = "RATE_LIMITED"
    default_message = "Juda koʻp urinish. Birozdan soʻng qayta urinib koʻring."
    status_code = 429

    def __init__(self, retry_after: int | None = None, message: str | None = None):
        headers = {"Retry-After": str(max(retry_after, 1))} if retry_after else None
        super().__init__(message, headers=headers)
        self.retry_after = retry_after


class InvalidTransitionError(DomainError):
    code = "INVALID_TRANSITION"
    default_message = "Bu amalni hozirgi holatda bajarib boʻlmaydi."
    status_code = 409


# --- auth ------------------------------------------------------------------------------


class NotAuthenticatedError(DomainError):
    code = "NOT_AUTHENTICATED"
    default_message = "Avval tizimga kiring."
    status_code = 401


class InvalidTokenError(NotAuthenticatedError):
    code = "INVALID_TOKEN"
    default_message = "Sessiya eskirdi. Qaytadan kiring."


class RefreshInvalidError(NotAuthenticatedError):
    code = "REFRESH_INVALID"
    default_message = "Sessiya eskirdi. Qaytadan kiring."


class InvalidInitDataError(NotAuthenticatedError):
    code = "INVALID_INIT_DATA"
    default_message = "Telegram maʼlumotlari tasdiqlanmadi. Kabinetni bot orqali qayta oching."


class InitDataExpiredError(NotAuthenticatedError):
    code = "INIT_DATA_EXPIRED"
    default_message = "Sessiya eskirdi. Kabinetni bot orqali qayta oching."


class InvalidCodeError(DomainError):
    code = "INVALID_CODE"
    default_message = "Kod notoʻgʻri yoki eskirgan."
    status_code = 400


class CodeLockedError(DomainError):
    code = "CODE_LOCKED"
    default_message = "Juda koʻp notoʻgʻri urinish. 15 daqiqadan soʻng qayta urinib koʻring."
    status_code = 429


class InvalidCredentialsError(NotAuthenticatedError):
    code = "INVALID_CREDENTIALS"
    default_message = "Telefon raqam yoki parol notoʻgʻri."


class CsrfCheckFailedError(DomainError):
    code = "CSRF_CHECK_FAILED"
    default_message = "Soʻrov rad etildi."
    status_code = 403


class ForbiddenError(DomainError):
    code = "FORBIDDEN"
    default_message = "Ruxsat yoʻq."
    status_code = 403


class NotAStudentError(ForbiddenError):
    code = "NOT_A_STUDENT"
    default_message = "Bu raqam oʻquvchilar roʻyxatida topilmadi."


class AccountInactiveError(ForbiddenError):
    code = "ACCOUNT_INACTIVE"
    default_message = "Hisobingiz hozircha faol emas. Savollar boʻlsa, ustozga murojaat qiling."


# --- groups / enrollment -----------------------------------------------------------------


class GroupArchivedError(DomainError):
    code = "GROUP_ARCHIVED"
    default_message = "Bu guruh arxivlangan."
    status_code = 409


class GroupFullError(DomainError):
    code = "GROUP_FULL"
    default_message = "Bu guruhda boʻsh joy qolmadi."
    status_code = 409


class GroupNameTakenError(DomainError):
    code = "GROUP_NAME_TAKEN"
    default_message = "Bu nomli guruh allaqachon bor."
    status_code = 409


class CapacityTooSmallError(DomainError):
    code = "CAPACITY_TOO_SMALL"
    default_message = "Sigʻim guruhdagi faol oʻquvchilar sonidan kam boʻlishi mumkin emas."
    status_code = 409


class CannotEnrollTeacherError(DomainError):
    code = "CANNOT_ENROLL_TEACHER"
    default_message = "Bu raqam ustozga tegishli — uni oʻquvchi qilib boʻlmaydi."
    status_code = 409


class AlreadyEnrolledError(DomainError):
    code = "ALREADY_ENROLLED"
    default_message = "Bu oʻquvchi allaqachon shu guruhda."
    status_code = 409


# --- applications / join / access ----------------------------------------------------------


class ApplicationLinkInvalidError(DomainError):
    code = "APP_LINK_INVALID"
    default_message = (
        "Bu havola eskirgan yoki notoʻgʻri. Iltimos, saytdan arizani qaytadan yuboring."
    )
    status_code = 410


class AppAlreadyConfirmedError(DomainError):
    code = "APP_ALREADY_CONFIRMED"
    default_message = "Bu ariza allaqachon tasdiqlangan ✅"
    status_code = 409


class JoinLinkInvalidError(DomainError):
    code = "JOIN_LINK_INVALID"
    default_message = "Bu QR-kod eskirgan yoki yopilgan. Ustozdan yangisini soʻrang."
    status_code = 410


class JoinAlreadyMemberError(DomainError):
    code = "JOIN_ALREADY_MEMBER"
    default_message = "Siz allaqachon shu guruhdasiz."
    status_code = 409


class AlreadyDecidedError(InvalidTransitionError):
    code = "ALREADY_DECIDED"
    default_message = "Bu soʻrov allaqachon koʻrib chiqilgan."


class TelegramInUseError(DomainError):
    code = "TELEGRAM_IN_USE"
    default_message = "Bu Telegram hisob boshqa foydalanuvchiga bogʻlangan."
    status_code = 409


class TeacherExistsError(DomainError):
    code = "TEACHER_EXISTS"
    default_message = "Ustoz allaqachon mavjud."
    status_code = 409
