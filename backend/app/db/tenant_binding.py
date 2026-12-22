"""Binds the tenant of a request to every statement of its session (#282).

The installed policies read the tenant from request.jwt.claims (through
auth.*()) and from app.current_tenant_id / app.current_user_id. A NOBYPASSRLS
role sees its own tenant only when all three are set.

Every binding is transaction-local (set_config(..., true)): a session-wide value
would stay on the pooled connection for the next request. The catch: once a
binding ended, the three settings hold '' on that connection, not NULL, and the
policies on audit_log and deletion_requests cast them to uuid without NULLIF -
''::uuid raises 22P02. A request without a tenant therefore gets a context too:
a nil uuid and empty claims match no row and raise nothing.

The claims carry what auth.tenant_id() and auth.uid() read, sub and tenant_id.
No policy reads a role from them: auth.is_admin() looks the role up in mitarbeiter.
"""
import json

from sqlalchemy import event, text

NIL = "00000000-0000-0000-0000-000000000000"

_BIND = text(
    "SELECT set_config('app.current_tenant_id', :tenant, true), "
    "set_config('app.current_user_id', :user, true), "
    "set_config('request.jwt.claims', :claims, true)"
)


def _context(state) -> dict:
    # Starlette's State raises AttributeError for a key nobody set: a request whose
    # state was never filled gets the empty context, not an error
    tenant, user = getattr(state, "tenant_id", None), getattr(state, "user_id", None)
    if not tenant:
        return {"tenant": NIL, "user": NIL, "claims": "{}"}
    claims = {"tenant_id": str(tenant)}
    if user:
        claims["sub"] = str(user)
    return {"tenant": str(tenant), "user": str(user) if user else NIL, "claims": json.dumps(claims)}


def bind_tenant_per_transaction(session, state) -> None:
    """Run every statement of `session` with the tenant `state` (request.state) names.

    after_begin binds a transaction when it starts. do_orm_execute and
    before_flush only bind again when the context changed inside a transaction:
    get_current_user resolves the tenant through the same session, so API-key
    requests learn theirs only after their first statement.

    The events cover what the ORM executes. A statement sent on
    session.connection() does not pass them: right after a savepoint rollback
    it would run with the settings the savepoint restored - the context from
    before the savepoint - until the next ORM statement binds again. No caller
    in app/ sends statements that way.
    """
    bound = {"transaction": None, "context": None}

    def bind(sync_session, connection) -> None:
        transaction = sync_session.get_transaction()
        if transaction is None:  # do_orm_execute fires before the first statement starts one
            return
        wanted = _context(state)
        if bound["transaction"] is transaction and bound["context"] == wanted:
            return
        connection.execute(_BIND, wanted)
        bound.update(transaction=transaction, context=wanted)

    def on_begin(sync_session, transaction, connection) -> None:
        bind(sync_session, connection)

    def on_execute(execute_state) -> None:
        session = execute_state.session
        if session.get_transaction() is not None:
            bind(session, session.connection())

    def on_flush(sync_session, flush_context, instances) -> None:
        bind(sync_session, sync_session.connection())

    def on_soft_rollback(sync_session, previous_transaction) -> None:
        # ROLLBACK TO SAVEPOINT restores the settings of the savepoint: what the cache
        # remembers is gone, the next statement has to be bound again
        bound["transaction"] = None

    event.listen(session.sync_session, "after_begin", on_begin)
    event.listen(session.sync_session, "do_orm_execute", on_execute)
    event.listen(session.sync_session, "before_flush", on_flush)
    event.listen(session.sync_session, "after_soft_rollback", on_soft_rollback)
