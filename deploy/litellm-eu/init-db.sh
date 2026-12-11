#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 --username postgres --dbname gateway <<'SQL'
\getenv app_password GATEWAY_DB_PASSWORD
CREATE ROLE gateway LOGIN PASSWORD :'app_password';
ALTER DATABASE gateway OWNER TO gateway;
SQL
