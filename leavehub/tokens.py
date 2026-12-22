"""Имэйл баталгаажуулах хугацаатай, нэг удаагийн токен."""

from django.contrib.auth.tokens import PasswordResetTokenGenerator


class EmailVerificationTokenGenerator(PasswordResetTokenGenerator):
    """Хэрэглэгч идэвхжихэд хүчингүй болдог баталгаажуулах токен."""

    def _make_hash_value(self, user, timestamp):
        return (
            f'{user.pk}{timestamp}{user.email}{user.password}'
            f'{user.is_active}{user.last_login}'
        )


email_verification_token = EmailVerificationTokenGenerator()
