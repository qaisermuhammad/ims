from rest_framework.throttling import ScopedRateThrottle


class AuthenticationRateThrottle(ScopedRateThrottle):
    """Apply separate per-IP limits to authentication and verification operations."""

    def parse_rate(self, rate: str | None) -> tuple[int, int]:
        if self.scope.startswith("auth_") or self.scope in {
            "auth",
            "contact_verification",
            "password_reset",
        }:
            return 5, 15 * 60
        return super().parse_rate(rate)
