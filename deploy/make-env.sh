#!/bin/bash
# EXAMPLE. Writes the three settings files into /etc/uav-hub, with secrets made here and now,
# and gives the two database users their passwords. Run it once, as root:
#
#   sudo bash deploy/make-env.sh uav.example.org
#
# No secret is printed or stands on a command line, where other users could see it.
set -euo pipefail

host=${1:?"Usage: make-env.sh <the site's name, e.g. uav.example.org>"}
[[ $host =~ ^[a-z0-9-]+(\.[a-z0-9-]+)+$ ]] || { echo "$host is not a host name." >&2; exit 1; }
templates=$(cd "$(dirname "$0")/settings" && pwd)
target=/etc/uav-hub

install -d -o root -g root -m 755 "$target"
setfacl -b "$target" # nothing in it inherits rights that /etc may hand down
chmod 755 "$target"
for name in site owner backup; do
  if [[ -e $target/$name.env ]]; then
    echo "$target/$name.env exists already. Nothing was changed." >&2
    exit 1
  fi
done

secret_key=$(openssl rand -hex 32)
site_password=$(openssl rand -hex 24)
owner_password=$(openssl rand -hex 24)

cd /
runuser -u postgres -- psql -X -q -v ON_ERROR_STOP=1 <<SQL
SET log_statement = 'none';
SET log_min_duration_statement = -1;
SET log_min_error_statement = 'panic';
SET password_encryption = 'scram-sha-256';
ALTER ROLE uavhub PASSWORD '$site_password';
ALTER ROLE uavhub_owner PASSWORD '$owner_password';
SQL

umask 077
for name in site owner backup; do
  text=$(<"$templates/$name.env.example")
  text=${text//@HOST@/$host}
  text=${text//@SECRET_KEY@/$secret_key}
  text=${text//@SITE_PASSWORD@/$site_password}
  text=${text//@OWNER_PASSWORD@/$owner_password}
  install -m 600 /dev/null "$target/$name.env" # closed before the secrets are in it
  printf '%s\n' "$text" > "$target/$name.env"
  echo "$target/$name.env"
done
echo "Written, readable by root only. Next: the mail settings in $target/site.env."
