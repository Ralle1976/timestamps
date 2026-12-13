"""
TimeStamps Backend - Repositories

Repository-Schicht kapselt DB-Zugriffe. Router machen Validierung und
Orchestrierung, Repositories machen Datenhaltung über eine Source of Truth
(SQLAlchemy asyncpg mit PostgreSQL 16).
"""
