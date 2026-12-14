"""Probe every route of the live OpenAPI description.

Why: the first smoke covered 18 of 80 routes from a hand written list; three
of the routes it never called answered 500 in production. The probes are
derived from /openapi.json, so a new route is covered as soon as it is
mounted.

GET routes are called with usable values. Every other route is called with
ids that do not exist and - where the schema has required fields - an empty
body: the server has to reject that (4xx), must not crash (5xx) and must not
create anything (2xx). Real ids are used for GET only.
"""
import uuid
from urllib.parse import urlencode

METHODS = ("get", "post", "put", "patch", "delete")

# the call itself has an effect (ends the session, feeds the login counter,
# deletes the stored mail server); all are covered by explicit checks
SKIP = {
    ("post", "/auth/login"),
    ("post", "/auth/admin/login"),
    ("post", "/auth/mfa/setup"),
    ("post", "/auth/passkeys/login/options"),
    ("post", "/auth/passkeys/login/verify"),
    ("post", "/auth/passkeys/mfa/options"),
    ("post", "/auth/passkeys/mfa/verify"),
    ("post", "/auth/passkeys/register/options"),
    ("post", "/auth/logout"),
    ("post", "/planungstafel/monitor/token"),
    ("delete", "/settings/mail"),
    ("delete", "/auth/demo-sandbox"),
}
# an empty call is valid here and changes nothing
EMPTY_IS_VALID = {("post", "/audit/manual-check")}


def _resolve(schema, spec):
    while "$ref" in schema:
        schema = spec["components"]["schemas"][schema["$ref"].rsplit("/", 1)[-1]]
    return schema


def _rejects_empty_body(operation, spec) -> bool:
    """True when validation rejects an empty body - only then is a blind
    call guaranteed to be free of side effects."""
    content = operation["requestBody"]["content"]
    schema = _resolve((content.get("application/json") or next(iter(content.values())))["schema"], spec)
    alternatives = [_resolve(option, spec) for option in schema.get("anyOf", [])] or [schema]
    return any(option.get("required") for option in alternatives)


def _value(param, today):
    name, schema = param["name"], param.get("schema", {})
    if schema.get("enum"):
        return schema["enum"][0]
    if name.endswith("_id"):
        return str(uuid.uuid4())
    if name == "datum":
        return "1900-01-01"  # no holiday was ever registered on this day
    if name == "jahr" and schema.get("type") == "integer":
        return int(today[:4])
    if name == "monat":
        return int(today[5:7]) if schema.get("type") == "integer" else today[:7]
    if name in ("von", "bis", "date_from", "date_to") or schema.get("format") == "date":
        return today
    if schema.get("type") == "integer":
        minimum = schema.get("minimum")
        return max(1, int(minimum)) if minimum is not None else 1
    if schema.get("type") == "boolean":
        return True
    return "e2e"


def run(call, spec, token, today, real=None, prefix="/api/v1", call_root=None):
    """Calls every route once. `call` gets paths relative to `prefix`,
    `call_root` the absolute paths mounted outside it (/, /health, /ready).
    Returns the counts and, per finding, a list of 'METHOD /route' labels
    (crashed with status and answer)."""
    real = real or {}
    result = {
        "statuses": {}, "crashed": [], "accepted": [], "not_implemented": [],
        "skipped": [], "limited": [],
    }
    for path, operations in sorted(spec["paths"].items()):
        on_root = not path.startswith(prefix)
        route = path if on_root else path[len(prefix):]
        for method, operation in operations.items():
            if method not in METHODS:
                continue
            label = f"{method.upper()} {route}"
            if (method, route) in SKIP:
                result["skipped"].append(label)
                continue
            params = operations.get("parameters", []) + operation.get("parameters", [])
            url = route
            for param in params:
                if param["in"] == "path":
                    known = real.get(param["name"]) if method == "get" else None
                    url = url.replace("{" + param["name"] + "}", str(known or _value(param, today)))
            query = {p["name"]: _value(p, today) for p in params if p["in"] == "query" and p.get("required")}
            if query:
                url += "?" + urlencode(query)
            body = None
            if method != "get":
                if "requestBody" in operation and not _rejects_empty_body(operation, spec):
                    result["skipped"].append(f"{label} (optional body)")
                    continue
                body = {}

            handler = (call_root or call) if on_root else call
            status, parsed, _ = handler(method.upper(), url, body, token=token)
            result["statuses"][label] = status
            if status == 429:
                result["limited"].append(label)
            elif status == 501:
                result["not_implemented"].append(label)
            elif status >= 500:
                result["crashed"].append(f"{label} -> {status} {str(parsed)[:80]}")
            elif method != "get" and status < 300 and (method, route) not in EMPTY_IS_VALID:
                result["accepted"].append(f"{label} -> {status}")
    return result
