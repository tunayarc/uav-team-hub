#!/bin/bash
# EXAMPLE. The nightly backup, as the user uavhub-backup: one verified archive for this server,
# and the same archive encrypted for the person who keeps the copies elsewhere. Only that
# person has the key to open it. It ends with an error code when anything went wrong.
set -euo pipefail
umask 077

python=${UAV_HUB_PYTHON:-/opt/uav-hub/venv/bin/python}
key=${UAV_HUB_KEY:-/etc/uav-hub/offsite.pub}
outbox=${UAV_HUB_OUTBOX:-/srv/uav-hub-offsite/outbox}
keep=14
cd "$(dirname "$0")/.."

# An archive with something missing is kept and ends with an error: it goes out as well.
status=0
"$python" manage.py backup || status=$?

newest=$(find "$BACKUP_DIR" -maxdepth 1 -name 'uav-hub-*.zip' | sort | tail -n 1)
[[ -n $newest ]] || { echo "There is no archive in $BACKUP_DIR." >&2; exit 1; }
out=$outbox/$(basename "$newest").age
if [[ ! -e $out ]]; then
  trap 'rm -f "$out.part"' EXIT
  age --encrypt --recipients-file "$key" --output "$out.part" "$newest"
  chmod 640 "$out.part" # the group of the folder is the one user who may fetch it
  mv "$out.part" "$out"
  echo "Encrypted: $out"
fi

find "$outbox" -maxdepth 1 -name 'uav-hub-*.zip.age' | sort | head -n "-$keep" |
  while IFS= read -r old; do
    rm -- "$old"
    echo "Removed the old copy $(basename "$old")"
  done
exit "$status"
