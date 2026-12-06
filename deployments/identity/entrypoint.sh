#!/bin/bash
set -euo pipefail
set +x

# Compose file secrets are bind mounts, not a native Keycloak *_FILE option.
# Never log values or put credentials in command-line arguments.
read_secret() {
    local value
    [[ -f "$1" && -r "$1" ]] || { echo 'Required identity secret is unreadable' >&2; exit 1; }
    value=$(<"$1")
    [[ -n "$value" && "$value" != *$'\n'* && "$value" != *$'\r'* ]] || {
        echo 'Identity secrets must contain a single nonempty line' >&2; exit 1;
    }
    printf -v "$2" '%s' "$value"
}

read_secret /run/secrets/keycloak_db_password KCRAW_DB_PASSWORD
export KCRAW_DB_PASSWORD
if [[ "${IDENTITY_BOOTSTRAP:-0}" == 1 ]]; then
    read_secret /run/secrets/bootstrap_admin_username KCRAW_BOOTSTRAP_ADMIN_USERNAME
    read_secret /run/secrets/bootstrap_admin_password KCRAW_BOOTSTRAP_ADMIN_PASSWORD
    export KCRAW_BOOTSTRAP_ADMIN_USERNAME KCRAW_BOOTSTRAP_ADMIN_PASSWORD
fi
exec /opt/keycloak/bin/kc.sh "$@"
