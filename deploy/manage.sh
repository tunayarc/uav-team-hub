#!/bin/bash
# EXAMPLE. Runs a command of the site as the right Linux user with the right settings:
#
#   sudo uav-hub-manage owner migrate
#
#   site    the site's own user: imports, createsuperuser, check_rules, check --deploy
#   owner   owns the tables: migrate, createcachetable, db_privileges, restore, move, collectstatic
#   backup  reads everything, for the backup
#
# systemd reads the settings file as root and hands them over, exactly as for the site. So no
# user can read the file of another, and none of them is in a shell's history.
set -euo pipefail

case ${1:-} in
  site) user=uavhub ;;
  owner) user=uavhub-owner ;;
  backup) user=uavhub-backup ;;
  *) echo "Usage: uav-hub-manage site|owner|backup <command> [options]" >&2; exit 2 ;;
esac
settings=/etc/uav-hub/$1.env
shift

exec systemd-run --quiet --collect --wait --pipe --pty --service-type=exec \
  --uid="$user" --working-directory=/opt/uav-hub/code \
  --property=EnvironmentFile="$settings" --property=UMask=0027 \
  /opt/uav-hub/venv/bin/python manage.py "$@"
