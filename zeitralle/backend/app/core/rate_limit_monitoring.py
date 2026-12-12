"""
TimeStamps Backend - Rate Limit Monitoring
Überwachung von Rate-Limit-Events und Anomalie-Erkennung

WICHTIG: Hilft bei der Identifikation von Missbrauch und DDoS-Versuchen
"""
import structlog
from datetime import datetime, timezone, timedelta
from typing import Dict, Optional
from collections import defaultdict, deque
import uuid

logger = structlog.get_logger()


# =============================================================================
# IN-MEMORY TRACKING (für schnelle Anomalie-Erkennung)
# =============================================================================

class RateLimitMonitor:
    """
    Monitor für Rate-Limit-Events

    Features:
    - Track rate limit violations per IP
    - Detect suspicious patterns
    - Alert on potential attacks
    """

    def __init__(self):
        # Track violations per IP (last 1 hour)
        self.violations_by_ip: Dict[str, deque] = defaultdict(lambda: deque(maxlen=100))

        # Track violations per user (last 1 hour)
        self.violations_by_user: Dict[str, deque] = defaultdict(lambda: deque(maxlen=100))

        # Track violations per endpoint
        self.violations_by_endpoint: Dict[str, int] = defaultdict(int)

    def log_violation(
        self,
        ip_address: str,
        endpoint: str,
        user_id: Optional[uuid.UUID] = None,
        tenant_id: Optional[uuid.UUID] = None,
    ):
        """
        Logge Rate-Limit-Verletzung

        Args:
            ip_address: IP-Adresse des Clients
            endpoint: Betroffener Endpoint
            user_id: Optional User ID
            tenant_id: Optional Tenant ID
        """
        now = datetime.now(timezone.utc)

        # Track by IP
        self.violations_by_ip[ip_address].append(now)

        # Track by user
        if user_id:
            self.violations_by_user[str(user_id)].append(now)

        # Track by endpoint
        self.violations_by_endpoint[endpoint] += 1

        # Log the violation
        logger.warning(
            "rate_limit_exceeded",
            ip_address=ip_address,
            endpoint=endpoint,
            user_id=str(user_id) if user_id else None,
            tenant_id=str(tenant_id) if tenant_id else None,
            timestamp=now.isoformat(),
        )

        # Check for anomalies
        self._check_anomalies(ip_address, endpoint, user_id)

    def _check_anomalies(
        self, ip_address: str, endpoint: str, user_id: Optional[uuid.UUID] = None
    ):
        """
        Prüfe auf verdächtige Muster

        Anomalie-Indikatoren:
        - >10 violations in 5 minutes (same IP)
        - >20 violations in 1 hour (same IP)
        - >5 violations in 1 minute (same user)
        """
        now = datetime.now(timezone.utc)

        # Check IP violations
        ip_violations = self.violations_by_ip[ip_address]
        if len(ip_violations) > 0:
            # Count violations in last 5 minutes
            five_min_ago = now - timedelta(minutes=5)
            recent_violations = sum(1 for v in ip_violations if v > five_min_ago)

            if recent_violations >= 10:
                logger.error(
                    "rate_limit_anomaly_detected",
                    type="excessive_violations_5min",
                    ip_address=ip_address,
                    endpoint=endpoint,
                    violation_count=recent_violations,
                    message="ALERT: Possible DDoS attempt or malicious activity",
                )
                # TODO: Trigger alert (email, Slack, PagerDuty, etc.)
                # TODO: Consider auto-blocking IP

            # Count violations in last hour
            one_hour_ago = now - timedelta(hours=1)
            hourly_violations = sum(1 for v in ip_violations if v > one_hour_ago)

            if hourly_violations >= 20:
                logger.error(
                    "rate_limit_anomaly_detected",
                    type="excessive_violations_1hour",
                    ip_address=ip_address,
                    endpoint=endpoint,
                    violation_count=hourly_violations,
                    message="ALERT: Persistent rate limit violations",
                )

        # Check user violations
        if user_id:
            user_violations = self.violations_by_user[str(user_id)]
            if len(user_violations) > 0:
                one_min_ago = now - timedelta(minutes=1)
                recent_violations = sum(1 for v in user_violations if v > one_min_ago)

                if recent_violations >= 5:
                    logger.error(
                        "rate_limit_anomaly_detected",
                        type="user_excessive_violations",
                        user_id=str(user_id),
                        endpoint=endpoint,
                        violation_count=recent_violations,
                        message="ALERT: User repeatedly hitting rate limits",
                    )
                    # TODO: Notify admin
                    # TODO: Consider temporary user suspension

    def get_statistics(self) -> dict:
        """
        Hole aktuelle Rate-Limit-Statistiken

        Returns:
            Dict mit Statistiken
        """
        now = datetime.now(timezone.utc)
        one_hour_ago = now - timedelta(hours=1)

        # Count active violators (last hour)
        active_ips = sum(
            1
            for violations in self.violations_by_ip.values()
            if any(v > one_hour_ago for v in violations)
        )

        active_users = sum(
            1
            for violations in self.violations_by_user.values()
            if any(v > one_hour_ago for v in violations)
        )

        # Total violations (last hour)
        total_violations_hour = sum(
            sum(1 for v in violations if v > one_hour_ago)
            for violations in self.violations_by_ip.values()
        )

        # Top violating IPs
        top_ips = sorted(
            [
                (ip, sum(1 for v in violations if v > one_hour_ago))
                for ip, violations in self.violations_by_ip.items()
            ],
            key=lambda x: x[1],
            reverse=True,
        )[:5]

        # Top endpoints
        top_endpoints = sorted(
            self.violations_by_endpoint.items(), key=lambda x: x[1], reverse=True
        )[:5]

        return {
            "period": "last_1_hour",
            "total_violations": total_violations_hour,
            "active_violating_ips": active_ips,
            "active_violating_users": active_users,
            "top_violating_ips": [{"ip": ip, "count": count} for ip, count in top_ips],
            "top_endpoints": [
                {"endpoint": ep, "count": count} for ep, count in top_endpoints
            ],
            "timestamp": now.isoformat(),
        }

    def cleanup_old_data(self):
        """
        Cleanup alte Daten (älter als 1 Stunde)

        Sollte periodisch aufgerufen werden (z.B. alle 10 Minuten)
        """
        now = datetime.now(timezone.utc)
        one_hour_ago = now - timedelta(hours=1)

        # Clean IP violations
        for ip, violations in list(self.violations_by_ip.items()):
            # Remove old violations
            while violations and violations[0] < one_hour_ago:
                violations.popleft()

            # Remove empty entries
            if not violations:
                del self.violations_by_ip[ip]

        # Clean user violations
        for user_id, violations in list(self.violations_by_user.items()):
            while violations and violations[0] < one_hour_ago:
                violations.popleft()

            if not violations:
                del self.violations_by_user[user_id]

        logger.debug("rate_limit_monitor_cleanup", message="Cleaned up old violation data")


# =============================================================================
# SINGLETON INSTANCE
# =============================================================================

rate_limit_monitor = RateLimitMonitor()


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================


def log_rate_limit_violation(
    ip_address: str,
    endpoint: str,
    user_id: Optional[uuid.UUID] = None,
    tenant_id: Optional[uuid.UUID] = None,
):
    """
    Public API: Logge Rate-Limit-Verletzung

    Args:
        ip_address: IP-Adresse des Clients
        endpoint: Betroffener Endpoint
        user_id: Optional User ID
        tenant_id: Optional Tenant ID
    """
    rate_limit_monitor.log_violation(ip_address, endpoint, user_id, tenant_id)


def get_rate_limit_statistics() -> dict:
    """
    Public API: Hole Rate-Limit-Statistiken

    Returns:
        Dict mit Statistiken
    """
    return rate_limit_monitor.get_statistics()


def cleanup_rate_limit_data():
    """
    Public API: Cleanup alte Daten

    Sollte periodisch aufgerufen werden (z.B. via Background Task)
    """
    rate_limit_monitor.cleanup_old_data()


# =============================================================================
# CUSTOM RATE LIMIT ERROR HANDLER
# =============================================================================


def create_rate_limit_response(
    endpoint: str, retry_after: int, request_ip: str
) -> dict:
    """
    Erstelle detaillierte Rate-Limit-Error-Response

    Args:
        endpoint: Betroffener Endpoint
        retry_after: Sekunden bis zum nächsten Versuch
        request_ip: IP-Adresse des Clients

    Returns:
        Dict mit Error-Details
    """
    return {
        "error": "rate_limit_exceeded",
        "message": "Too many requests. Please try again later.",
        "retry_after_seconds": retry_after,
        "endpoint": endpoint,
        "documentation": "https://docs.zeitralle.de/api/rate-limits",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
