"""
TimeStamps Backend - Repositories

Repository-Schicht kapselt DB-Zugriffe. Router machen Validierung und
Orchestrierung, Repositories machen Datenhaltung. Eine Source of Truth
(SQLAlchemy asyncpg). Supabase-py wird nur noch für Auth genutzt.
"""
