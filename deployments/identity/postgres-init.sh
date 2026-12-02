#!/bin/bash
# Sourced by the official entrypoint only for an EMPTY database volume.
(
set -euo pipefail
set +x
export IDENTITY_APP_PASSWORD
IDENTITY_APP_PASSWORD=$(</run/secrets/postgres_app_init_password)
[[ -n "$IDENTITY_APP_PASSWORD" && "$IDENTITY_APP_PASSWORD" != *$'\n'* && "$IDENTITY_APP_PASSWORD" != *$'\r'* ]] || {
    echo 'Invalid app database password file' >&2; exit 1;
}
# psql imports the environment value; SQL quoting is handled by psql, and the
# password is never supplied as a process argument or printed by this script.
psql --no-psqlrc --quiet --set=ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
SET log_statement = 'none';
SET log_min_error_statement = 'panic';
\getenv app_password IDENTITY_APP_PASSWORD
CREATE ROLE keycloak LOGIN PASSWORD :'app_password';
ALTER DATABASE keycloak OWNER TO keycloak;
REVOKE CONNECT ON DATABASE keycloak FROM PUBLIC;
GRANT CONNECT ON DATABASE keycloak TO keycloak;
SQL
unset IDENTITY_APP_PASSWORD
)
