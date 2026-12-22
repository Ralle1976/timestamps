"""Base for models whose table no Alembic migration creates.

Base.metadata is the contract: Alembic compares a database against it
(``alembic check``) and ``create_all`` builds test databases from it, so it
has to hold exactly the migrated schema. A model without a revision keeps a
usable ORM class here, outside that contract — whatever imports it. Reads
have to guard on the table's existence (``app.db.tables.fehlende_tabellen``).

To migrate one of these tables: move the model to ``Base``, import it in
``app/models/__init__.py``, add it to ``TENANT_SCOPED_TABLES`` when it has a
``tenant_id``, and write the revision. ``ForeignKey`` and ``relationship``
by string name only resolve inside one MetaData, which is why these models
reference ``Tenant``/``Mitarbeiter`` columns directly and carry no
relationship to them.
"""
from sqlalchemy.orm import declarative_base

UnmigratedBase = declarative_base()
