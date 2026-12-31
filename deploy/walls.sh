#!/bin/bash
# EXAMPLE. Proves that each Linux user reaches only what it needs. Run it while the site runs:
#
#   sudo bash /opt/uav-hub/code/deploy/walls.sh
#
# It changes nothing. Every wall is tried, and one that does not hold shows the rights and ACL
# of the path and of each folder above it.
set -uo pipefail
cd /
[[ $EUID == 0 ]] || { echo "Run it with sudo." >&2; exit 2; }
failed=0

explain() {
  local path=$1 acl
  echo "    umask $(umask)"
  while true; do
    stat -c '    %A %U:%G %n' "$path"
    acl=$(getfacl --omit-header --absolute-names "$path" 2>&1 | grep -vE '^((user|group|other)::.*)?$')
    # shellcheck disable=SC2086 # one line for each entry
    [[ -z $acl ]] || printf '        ACL %s\n' $acl
    [[ $path != / ]] || break
    path=$(dirname "$path")
  done
}

wrong() { # <what> <path>
  echo "NOT SAFE: $1"
  failed=$((failed + 1))
  [[ ! -e $2 ]] || explain "$2"
}

# This user must fail with this command; the path comes last.
denied() {
  local path=${*: -1} there
  there=$path
  if [[ $2 == touch ]]; then
    there=$(dirname "$path")
    rm -f "$path"
  fi
  if ! id "$1" > /dev/null 2>&1 || [[ ! -e $there ]]; then
    wrong "$* (there is no such user or path, so this proves nothing)" "$there"
  elif runuser -u "$1" -- "${@:2}" > /dev/null 2>&1; then
    [[ $2 != touch ]] || rm -f "$path"
    wrong "$*" "$there"
  else
    echo "ok, refused: $*"
  fi
}

# This `find` must find nothing.
nothing() {
  local what=$1 found
  shift
  found=$(find "$@" 2>&1 | head -n 5)
  if [[ -z $found ]]; then
    echo "ok, $what"
  else
    wrong "not true: $what. The first of what is wrong:"$'\n'"$found" "$(head -n 1 <<< "$found")"
  fi
}

denied uavhub ls /srv/uav-hub-backup/archives
denied uavhub ls /srv/uav-hub-offsite/outbox
denied uavhub cat /etc/uav-hub/owner.env
denied uavhub touch /opt/uav-hub/code/.wall
denied uavhub-backup touch /srv/uav-hub/var/.wall
denied www-data ls /srv/uav-hub/var
denied nobody test -w /run/uav-hub.sock

# With an ACL the group's bits are the most that any of its entries can give, so -perm sees it.
nothing "only root can change the code and the Python packages" \
  /opt/uav-hub ! -type l '(' ! -user root -o -perm /022 ')'
nothing "only their owner can change the static files" /srv/uav-hub/static ! -type l -perm /022
nothing "only root can read the settings" /etc/uav-hub -name '*.env' '(' ! -user root -o -perm /077 ')'
nothing "only root can rename the folders above them" -H / /opt /srv /etc /etc/uav-hub /srv/uav-hub \
  /srv/uav-hub-backup /srv/uav-hub-offsite -maxdepth 0 '(' ! -user root -o -perm /022 ')'

if ((failed)); then
  echo "$failed of these walls do not hold. Do not go on: docs/DEPLOY.md, chapter 5.4." >&2
  exit 1
fi
