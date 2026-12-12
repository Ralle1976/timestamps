-- Kompatibilitaets-Shim fuer die Test-DB: das Schema `auth` mit auth.uid().
--
-- Warum es das braucht
-- --------------------
-- Die handgeschriebenen Basis-SQL-Dateien stammen aus der Supabase-Zeit und
-- benutzen auth.uid() / auth.tenant_id() / auth.user_id() / auth.is_admin().
-- In Supabase lieferte das Schema `auth` diese Funktionen mit; die App ist
-- aber self-hosted (Supabase wurde am 2026-11-19 abgeloest) und setzt
-- keinerlei Session-Settings - die Aufrufe liefern in Produktion also NULL.
--
-- Damit die Basis-SQL-Dateien unveraendert anwendbar bleiben, legt dieser
-- Shim das Schema und die vier Funktionen an. auth.uid() liest zuerst
-- app.current_user_id, dann den Supabase-JWT-Claim - dieselbe Reihenfolge,
-- die die Legacy-Policies erwarten. Ist nichts gesetzt, kommt NULL heraus:
-- das entspricht dem Produktionsverhalten.
--
-- Der Shim aendert keine App-Logik. Er macht nur den Aufbau der Test-DB
-- reproduzierbar.

CREATE SCHEMA IF NOT EXISTS auth;

-- uid() liefert die UUID des aktuellen Nutzers oder NULL.
CREATE OR REPLACE FUNCTION auth.uid()
RETURNS UUID AS $$
    SELECT COALESCE(
        NULLIF(current_setting('app.current_user_id', true), ''),
        (NULLIF(current_setting('request.jwt.claims', true), '')::json ->> 'sub')
    )::UUID;
$$ LANGUAGE SQL STABLE;

-- tenant_id() liefert die Mandanten-UUID aus den JWT-Claims oder NULL.
CREATE OR REPLACE FUNCTION auth.tenant_id()
RETURNS UUID AS $$
    SELECT COALESCE(
        NULLIF(current_setting('app.current_tenant_id', true), ''),
        (NULLIF(current_setting('request.jwt.claims', true), '')::json ->> 'tenant_id')
    )::UUID;
$$ LANGUAGE SQL STABLE;

-- user_id() ist Kompatibilitaet fuer die Legacy-Policies. is_admin() bleibt
-- hier bewusst weg: die Funktion greift auf `mitarbeiter` zu, und die
-- Tabelle existiert erst nach 001_initial_schema.sql. Die Basis-Dateien 002
-- und 003 definieren is_admin() mit Tabellenzugriff selbst.
CREATE OR REPLACE FUNCTION auth.user_id()
RETURNS UUID AS $$
    SELECT auth.uid();
$$ LANGUAGE SQL STABLE;
