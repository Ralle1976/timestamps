"""
TimeStamps Backend - Security Metrics & Monitoring
Tracks security events and exposes Prometheus metrics for monitoring

Metrics Tracked:
- Failed authentication attempts
- Rate limit violations
- Suspicious activity
- Invalid input attempts
- Cross-tenant access attempts
"""
from typing import Optional, Dict
from datetime import datetime, timezone
from collections import defaultdict
import structlog
import threading
import uuid

# Prometheus client (optional, install with: pip install prometheus-client)
try:
    from prometheus_client import Counter, Histogram, Gauge, Info  # noqa: F401 — availability probe
    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False

logger = structlog.get_logger()


# =============================================================================
# PROMETHEUS METRICS
# =============================================================================

if PROMETHEUS_AVAILABLE:
    # Authentication metrics
    auth_attempts_total = Counter(
        'timestamps_auth_attempts_total',
        'Total authentication attempts',
        ['status', 'method']
    )

    auth_failures_total = Counter(
        'timestamps_auth_failures_total',
        'Total failed authentication attempts',
        ['reason', 'tenant_id']
    )

    # Rate limiting metrics
    rate_limit_hits_total = Counter(
        'timestamps_rate_limit_hits_total',
        'Total rate limit violations',
        ['endpoint', 'tenant_id']
    )

    # Security event metrics
    security_events_total = Counter(
        'timestamps_security_events_total',
        'Total security events detected',
        ['event_type', 'severity', 'tenant_id']
    )

    # Input validation metrics
    validation_failures_total = Counter(
        'timestamps_validation_failures_total',
        'Total input validation failures',
        ['field', 'error_type']
    )

    # Suspicious activity metrics
    suspicious_activity_total = Counter(
        'timestamps_suspicious_activity_total',
        'Total suspicious activity detected',
        ['activity_type', 'tenant_id', 'user_id']
    )

    # Request latency histogram
    request_duration_seconds = Histogram(
        'timestamps_request_duration_seconds',
        'Request duration in seconds',
        ['method', 'endpoint', 'status_code']
    )

    # Active sessions gauge
    active_sessions = Gauge(
        'timestamps_active_sessions',
        'Number of active user sessions',
        ['tenant_id']
    )

    # Security score gauge (0-100)
    security_score = Gauge(
        'timestamps_security_score',
        'Overall security score (0-100)',
        ['component']
    )


# =============================================================================
# IN-MEMORY METRICS (Fallback if Prometheus not available)
# =============================================================================

class InMemoryMetrics:
    """
    In-memory metrics storage for when Prometheus is not available
    This is a simple fallback for development/testing
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._metrics = defaultdict(int)
        self._events = []  # List of security events

    def increment(self, metric_name: str, labels: Dict = None):
        """Increment a counter metric"""
        with self._lock:
            key = f"{metric_name}:{str(labels)}" if labels else metric_name
            self._metrics[key] += 1

    def set_gauge(self, metric_name: str, value: float, labels: Dict = None):
        """Set a gauge metric"""
        with self._lock:
            key = f"{metric_name}:{str(labels)}" if labels else metric_name
            self._metrics[key] = value

    def record_event(self, event: Dict):
        """Record a security event"""
        with self._lock:
            event['timestamp'] = datetime.now(timezone.utc).isoformat()
            self._events.append(event)
            # Keep only last 1000 events
            if len(self._events) > 1000:
                self._events = self._events[-1000:]

    def get_metrics(self) -> Dict:
        """Get all metrics"""
        with self._lock:
            return dict(self._metrics)

    def get_events(self, limit: int = 100) -> list:
        """Get recent security events"""
        with self._lock:
            return self._events[-limit:]


# Global in-memory metrics instance
_in_memory_metrics = InMemoryMetrics()


# =============================================================================
# SECURITY METRICS SERVICE
# =============================================================================

class SecurityMetrics:
    """
    Security metrics tracking and monitoring service
    """

    @staticmethod
    def track_auth_attempt(
        success: bool,
        method: str = "jwt",
        reason: Optional[str] = None,
        tenant_id: Optional[uuid.UUID] = None,
        user_id: Optional[uuid.UUID] = None,
        ip_address: Optional[str] = None,
    ):
        """
        Track authentication attempt

        Args:
            success: Whether auth was successful
            method: Auth method (jwt, password, etc.)
            reason: Failure reason if unsuccessful
            tenant_id: Tenant ID
            user_id: User ID
            ip_address: Client IP address
        """
        status = "success" if success else "failure"

        # Prometheus metrics
        if PROMETHEUS_AVAILABLE:
            auth_attempts_total.labels(status=status, method=method).inc()

            if not success and reason:
                auth_failures_total.labels(
                    reason=reason,
                    tenant_id=str(tenant_id) if tenant_id else "unknown"
                ).inc()

        # In-memory fallback
        _in_memory_metrics.increment(
            "auth_attempts",
            {"status": status, "method": method}
        )

        # Log event
        logger.info(
            "auth_attempt",
            success=success,
            method=method,
            reason=reason,
            tenant_id=str(tenant_id) if tenant_id else None,
            user_id=str(user_id) if user_id else None,
            ip_address=ip_address,
        )

        # Record security event if failure
        if not success:
            SecurityMetrics.track_security_event(
                event_type="auth_failure",
                severity="medium",
                description=f"Authentication failed: {reason}",
                tenant_id=tenant_id,
                user_id=user_id,
                metadata={"method": method, "ip_address": ip_address},
            )

    @staticmethod
    def track_rate_limit_hit(
        endpoint: str,
        tenant_id: Optional[uuid.UUID] = None,
        user_id: Optional[uuid.UUID] = None,
        ip_address: Optional[str] = None,
    ):
        """
        Track rate limit violation

        Args:
            endpoint: API endpoint that was rate limited
            tenant_id: Tenant ID
            user_id: User ID
            ip_address: Client IP address
        """
        # Prometheus metrics
        if PROMETHEUS_AVAILABLE:
            rate_limit_hits_total.labels(
                endpoint=endpoint,
                tenant_id=str(tenant_id) if tenant_id else "unknown"
            ).inc()

        # In-memory fallback
        _in_memory_metrics.increment(
            "rate_limit_hits",
            {"endpoint": endpoint}
        )

        # Log event
        logger.warning(
            "rate_limit_hit",
            endpoint=endpoint,
            tenant_id=str(tenant_id) if tenant_id else None,
            user_id=str(user_id) if user_id else None,
            ip_address=ip_address,
        )

        # Record security event
        SecurityMetrics.track_security_event(
            event_type="rate_limit_violation",
            severity="low",
            description=f"Rate limit exceeded for {endpoint}",
            tenant_id=tenant_id,
            user_id=user_id,
            metadata={"endpoint": endpoint, "ip_address": ip_address},
        )

    @staticmethod
    def track_validation_failure(
        field: str,
        error_type: str,
        value: Optional[str] = None,
        tenant_id: Optional[uuid.UUID] = None,
    ):
        """
        Track input validation failure

        Args:
            field: Field name that failed validation
            error_type: Type of validation error (xss, sql_injection, etc.)
            value: The invalid value (sanitized for logging)
            tenant_id: Tenant ID
        """
        # Prometheus metrics
        if PROMETHEUS_AVAILABLE:
            validation_failures_total.labels(
                field=field,
                error_type=error_type
            ).inc()

        # In-memory fallback
        _in_memory_metrics.increment(
            "validation_failures",
            {"field": field, "error_type": error_type}
        )

        # Log event (sanitize value to prevent log injection)
        sanitized_value = value[:50] if value else None
        logger.warning(
            "validation_failure",
            field=field,
            error_type=error_type,
            value=sanitized_value,
            tenant_id=str(tenant_id) if tenant_id else None,
        )

    @staticmethod
    def track_suspicious_activity(
        activity_type: str,
        description: str,
        severity: str = "medium",
        tenant_id: Optional[uuid.UUID] = None,
        user_id: Optional[uuid.UUID] = None,
        ip_address: Optional[str] = None,
        metadata: Optional[Dict] = None,
    ):
        """
        Track suspicious activity

        Args:
            activity_type: Type of suspicious activity
            description: Human-readable description
            severity: Severity level (low, medium, high, critical)
            tenant_id: Tenant ID
            user_id: User ID
            ip_address: Client IP address
            metadata: Additional metadata
        """
        # Prometheus metrics
        if PROMETHEUS_AVAILABLE:
            suspicious_activity_total.labels(
                activity_type=activity_type,
                tenant_id=str(tenant_id) if tenant_id else "unknown",
                user_id=str(user_id) if user_id else "unknown"
            ).inc()

        # In-memory fallback
        _in_memory_metrics.increment(
            "suspicious_activity",
            {"activity_type": activity_type}
        )

        # Log event
        logger.warning(
            "suspicious_activity",
            activity_type=activity_type,
            description=description,
            severity=severity,
            tenant_id=str(tenant_id) if tenant_id else None,
            user_id=str(user_id) if user_id else None,
            ip_address=ip_address,
            metadata=metadata,
        )

        # Record security event
        SecurityMetrics.track_security_event(
            event_type=activity_type,
            severity=severity,
            description=description,
            tenant_id=tenant_id,
            user_id=user_id,
            metadata=metadata or {},
        )

    @staticmethod
    def track_security_event(
        event_type: str,
        severity: str,
        description: str,
        tenant_id: Optional[uuid.UUID] = None,
        user_id: Optional[uuid.UUID] = None,
        metadata: Optional[Dict] = None,
    ):
        """
        Track general security event

        Args:
            event_type: Type of security event
            severity: Severity level (low, medium, high, critical)
            description: Human-readable description
            tenant_id: Tenant ID
            user_id: User ID
            metadata: Additional metadata
        """
        # Prometheus metrics
        if PROMETHEUS_AVAILABLE:
            security_events_total.labels(
                event_type=event_type,
                severity=severity,
                tenant_id=str(tenant_id) if tenant_id else "unknown"
            ).inc()

        # In-memory fallback
        _in_memory_metrics.record_event({
            "event_type": event_type,
            "severity": severity,
            "description": description,
            "tenant_id": str(tenant_id) if tenant_id else None,
            "user_id": str(user_id) if user_id else None,
            "metadata": metadata or {},
        })

        # Log event
        logger.info(
            "security_event",
            event_type=event_type,
            severity=severity,
            description=description,
            tenant_id=str(tenant_id) if tenant_id else None,
            user_id=str(user_id) if user_id else None,
            metadata=metadata,
        )

        # Send alert for critical events
        if severity == "critical":
            SecurityMetrics._send_alert(
                event_type=event_type,
                description=description,
                metadata=metadata,
            )

    @staticmethod
    def update_security_score(component: str, score: float):
        """
        Update security score for a component

        Args:
            component: Component name (auth, validation, rls, etc.)
            score: Security score 0-100
        """
        if PROMETHEUS_AVAILABLE:
            security_score.labels(component=component).set(score)

        _in_memory_metrics.set_gauge(
            "security_score",
            score,
            {"component": component}
        )

    @staticmethod
    def get_metrics_summary() -> Dict:
        """
        Get summary of all security metrics

        Returns:
            Dictionary with metric summaries
        """
        return _in_memory_metrics.get_metrics()

    @staticmethod
    def get_recent_events(limit: int = 100) -> list:
        """
        Get recent security events

        Args:
            limit: Maximum number of events to return

        Returns:
            List of security events
        """
        return _in_memory_metrics.get_events(limit)

    @staticmethod
    def _send_alert(event_type: str, description: str, metadata: Optional[Dict] = None):
        """
        Send alert for critical security event

        This is a placeholder - implement with your alerting system
        (Slack, PagerDuty, email, etc.)
        """
        logger.critical(
            "security_alert",
            event_type=event_type,
            description=description,
            metadata=metadata,
        )

        # TODO: Integrate with alerting system
        # Examples:
        # - Send Slack message
        # - Create PagerDuty incident
        # - Send email to security team
        # - Post to security incident channel


# =============================================================================
# ANOMALY DETECTION
# =============================================================================

class AnomalyDetector:
    """
    Simple anomaly detection for security events
    """

    @staticmethod
    def check_failed_auth_anomaly(
        user_id: uuid.UUID,
        tenant_id: uuid.UUID,
        time_window_minutes: int = 5,
        threshold: int = 5,
    ) -> bool:
        """
        Check if user has too many failed auth attempts

        Args:
            user_id: User ID
            tenant_id: Tenant ID
            time_window_minutes: Time window to check
            threshold: Max failed attempts before flagging

        Returns:
            True if anomaly detected
        """
        # TODO: Implement with database or Redis
        # Query failed auth attempts in last N minutes
        # If count > threshold, return True

        # For now, log the check
        logger.debug(
            "anomaly_check_failed_auth",
            user_id=str(user_id),
            tenant_id=str(tenant_id),
            threshold=threshold,
        )

        return False

    @staticmethod
    def check_excessive_clockins(
        user_id: uuid.UUID,
        tenant_id: uuid.UUID,
        date: datetime,
        threshold: int = 20,
    ) -> bool:
        """
        Check if user has excessive clock-ins in one day

        Args:
            user_id: User ID
            tenant_id: Tenant ID
            date: Date to check
            threshold: Max clock-ins per day

        Returns:
            True if anomaly detected
        """
        # TODO: Implement with database query
        # Count clock-ins for user on given date
        # If count > threshold, return True

        logger.debug(
            "anomaly_check_excessive_clockins",
            user_id=str(user_id),
            tenant_id=str(tenant_id),
            date=date.isoformat(),
            threshold=threshold,
        )

        return False


# =============================================================================
# EXPORT METRICS ENDPOINT
# =============================================================================

def get_prometheus_metrics() -> str:
    """
    Get Prometheus metrics in text format

    Returns:
        Prometheus metrics as string
    """
    if PROMETHEUS_AVAILABLE:
        from prometheus_client import generate_latest
        return generate_latest().decode('utf-8')
    else:
        return "# Prometheus client not installed\n"


# =============================================================================
# USAGE EXAMPLES
# =============================================================================

"""
# Track authentication failure
SecurityMetrics.track_auth_attempt(
    success=False,
    method="jwt",
    reason="expired_token",
    tenant_id=tenant_id,
    user_id=user_id,
    ip_address=request.client.host
)

# Track rate limit hit
SecurityMetrics.track_rate_limit_hit(
    endpoint="/api/v1/zeiterfassung/clockin",
    tenant_id=tenant_id,
    user_id=user_id,
    ip_address=request.client.host
)

# Track validation failure (potential XSS)
SecurityMetrics.track_validation_failure(
    field="notiz",
    error_type="xss",
    value="<script>alert('xss')</script>",
    tenant_id=tenant_id
)

# Track suspicious activity
SecurityMetrics.track_suspicious_activity(
    activity_type="cross_tenant_access_attempt",
    description="User tried to access another tenant's data",
    severity="high",
    tenant_id=tenant_id,
    user_id=user_id,
    ip_address=request.client.host,
    metadata={"target_tenant_id": str(target_tenant_id)}
)
"""
