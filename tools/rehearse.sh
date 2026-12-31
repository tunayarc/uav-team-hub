#!/bin/bash
# The rehearsal of docs/DEPLOY.md on a fresh Ubuntu machine that is thrown away afterwards
# (.github/workflows/rehearsal.yml). With invented data only.
#
#   bash tools/rehearse.sh <step>
#
# The commands come out of docs/DEPLOY.md: `guide <name>` runs the block below the line
# "<!-- run: <name> -->". So what passes here is what the people who deploy copy.
set -euo pipefail

if [[ ${GITHUB_ACTIONS:-} != true ]]; then
  echo "This changes users, services and settings of the whole machine. It runs only on a" >&2
  echo "throwaway machine of GitHub Actions." >&2
  exit 2
fi

work=/tmp/rehearsal
export HOST=uav.example.org REPO=$work/hub.git VERSION=v0.0.1
mail=invented.admin@metu.edu.tr
password=Invented-9417-pw
site=https://$HOST
python=/opt/uav-hub/venv/bin/python
export REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt
cd "$(dirname "$0")/.."

guide() {
  local block
  block=$(awk -v start="<!-- run: $1 -->" '
    $0 == start { found = 1; next }
    found == 1 && $0 == "```bash" { found = 2; next }
    found == 2 && $0 == "```" { exit }
    found == 2' docs/DEPLOY.md)
  [[ -n $block ]] || { echo "DEPLOY.md has no block '$1'." >&2; exit 1; }
  echo "::group::DEPLOY.md, $1"
  # From a home folder that no other user may enter, and with the strictest umask of a server.
  install -d -m 700 "$work/home"
  (
    cd "$work/home"
    [[ $1 == packages ]] || umask 077
    bash -euo pipefail -c "$block"
  )
  echo "::endgroup::"
}

ok() { echo "ok: $*"; }
fail() { echo "::error::$*"; exit 1; }
refused() { if "$@" > "$work/refused" 2>&1; then fail "this should have failed: $*"; else ok "refused: $*"; fi; }
status() { curl -sS -o /dev/null -w '%{http_code}' "$@"; }
expect() { [[ $1 == "$2" ]] || fail "$3: $1, not $2"; ok "$3: $1"; }
visit() { "$python" tools/rehearse_site.py visit "$site" "$1" "$password" "$2" --forge; }
digest() { sudo uav-hub-manage site shell -v0 -c "$("$python" tools/rehearse_site.py digest)" | tr -d '\r'; }
same() { diff "$1" "$2" || fail "the data is not the same"; ok "$(wc -l < "$1") tables, every value the same: $3"; }
newest() { sudo ls "$1" | sort | tail -n 1; }

# A laptop: the same code with SQLite, no server settings, a folder of its own.
laptop() {
  env -i PATH="$PATH" HOME="$HOME" PYTHONUTF8=1 SITE_ENV=local DEBUG=True SECRET_KEY=invented \
    VAR_DIR="$work/laptop" DATABASE_URL="${LAPTOP_DB:-sqlite:///$work/laptop/db.sqlite3}" \
    MEDIA_ROOT="${LAPTOP_MEDIA:-$work/laptop/media}" DJANGO_SUPERUSER_PASSWORD="$password" \
    "$python" "$@"
}

# The laptop's site, until stop_laptop. LAPTOP_DB and LAPTOP_MEDIA choose its data.
start_laptop() {
  laptop manage.py runserver --noreload "127.0.0.1:$1" > "$work/runserver" 2>&1 &
  runs=$!
  for _ in {1..30}; do
    curl -sf -o /dev/null "http://127.0.0.1:$1/accounts/login/" && return
    sleep 1
  done
  cat "$work/runserver"
  fail "the site on the laptop does not start"
}
stop_laptop() { pkill -P "$runs" || true; wait "$runs" || true; }

step_prepare() {
  mkdir -p "$work/laptop"
  guide packages
  sudo apt-get install -y -q python3-aiosmtpd

  # What this machine hands down to new folders. Then the worst a server can have: /opt and
  # /srv open to everybody, and every new folder in them too.
  echo "umask $(umask), with sudo $(sudo sh -c umask)"
  sudo getfacl --absolute-names /opt /srv /etc
  sudo chmod 777 /opt /srv
  sudo setfacl -d -m user:nobody:rwx,group::rwx,other::rwx /opt /srv
  sudo systemctl start postgresql nginx ssh
  echo "127.0.0.1 $HOST other.example.org" | sudo tee -a /etc/hosts

  # In place of Let's Encrypt: a certificate of our own that this machine trusts.
  sudo mkdir -p "/etc/letsencrypt/live/$HOST"
  sudo openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj "/CN=$HOST" \
    -addext "subjectAltName=DNS:$HOST,DNS:other.example.org" \
    -keyout "/etc/letsencrypt/live/$HOST/privkey.pem" \
    -out "/etc/letsencrypt/live/$HOST/fullchain.pem"
  sudo cp "/etc/letsencrypt/live/$HOST/fullchain.pem" /usr/local/share/ca-certificates/rehearsal.crt
  sudo update-ca-certificates

  # In place of a mail service: a folder.
  sudo systemd-run --unit=rehearsal-mail --uid="$(id -u)" \
    python3 -m aiosmtpd -n -l 127.0.0.1:2525 -c aiosmtpd.handlers.Mailbox "$work/mail"

  # In place of GitHub: a repository with two versions. The second changes one style sheet.
  git clone -q . "$work/two"
  git -C "$work/two" tag v0.0.1
  echo "/* the second version of the rehearsal */" >> "$work/two/static/css/tokens.css"
  git -C "$work/two" -c user.name=rehearsal -c user.email=rehearsal@example.org commit -qam "Second"
  git -C "$work/two" tag v0.0.2
  git clone -q --bare "$work/two" "$REPO"
  sudo chown -R root:root "$REPO"
}

step_install() {
  # The first look finds the open folders; closing them, the way back, and closing them again.
  guide look | tee "$work/look"
  grep -q "^NOT SAFE: /opt /srv$" "$work/look" || fail "the look does not see the open folders"
  getfacl --absolute-names /opt /srv > "$work/tops"
  guide close-top
  guide look | tee "$work/look"
  grep -q "^ok: only root can change them$" "$work/look" || fail "the folders are still open"
  guide close-top-back
  getfacl --absolute-names /opt /srv | diff "$work/tops" - || fail "the way back is not complete"
  guide close-top
  guide users
  guide code
  sudo setfacl -d -m user:nobody:rwx,group::rwx,other::rwx /etc
  guide database
  sudo setfacl -k /etc
  refused sudo uav-hub-manage site check
  grep -q "EMAIL_HOST is not set" "$work/refused" || fail "it does not say what is missing"
  sudo sed -i -e 's/^EMAIL_HOST=.*/EMAIL_HOST=127.0.0.1/' -e 's/^EMAIL_PORT=.*/EMAIL_PORT=2525/' \
    -e '$ a EMAIL_USE_TLS=False' /etc/uav-hub/site.env
  guide tables
  guide imports
  sudo uav-hub-manage site createsuperuser --noinput --email "$mail" \
    --first_name Invented --last_name Admin --department CNG
  sudo uav-hub-manage site shell -v0 -c "from accounts.models import User; u = User.objects.get(email='$mail'); u.set_password('$password'); u.save()"
  sudo uav-hub-manage site import_rules data/rules/2026-v7.json --actor "$mail"
}

step_start() {
  guide services
  guide webserver
  guide walls
  guide checks
  expect "$(status "https://other.example.org/")" 400 "another host name"
  visit "$mail" "First entry"
  "$python" tools/rehearse_site.py reset "$site" "$mail" "$work/mail"
  refused sudo grep -rF "$(cat "$work/reset-key")" /var/log/nginx
  head -c 43500000 /dev/zero > "$work/large"
  expect "$(status -F "x=@$work/large" "$site/accounts/login/")" 413 "a request of 43 MB"
}

step_nightly() {
  age-keygen -o "$work/uav-key.txt" 2> /dev/null
  OFFSITE_KEY=$(age-keygen -y "$work/uav-key.txt")
  ssh-keygen -q -t ed25519 -N '' -f "$work/uavhub_copy"
  COPY_KEY=$(cat "$work/uavhub_copy.pub")
  export OFFSITE_KEY COPY_KEY
  guide nightly
  digest > "$work/server.txt"
  guide copy-account

  # Tunay's side: fetch, try to write, open it without PostgreSQL.
  mkdir -p "$work/copies"
  ssh-keyscan -t ed25519 "$HOST" > "$work/known" 2> /dev/null
  fetch=(sftp -q -b - -i "$work/uavhub_copy" -o "UserKnownHostsFile=$work/known" "uavhub-copy@$HOST")
  echo "get outbox/*.age $work/copies/" | "${fetch[@]}"
  copy=$(find "$work/copies" -name '*.age' | sort | tail -n 1)
  [[ -n $copy ]] || fail "nothing was fetched"
  refused "${fetch[@]}" <<< "put $work/known outbox/x"
  refused "${fetch[@]}" <<< "rm outbox/$(basename "$copy")"
  refused "${fetch[@]}" <<< "ls /etc"
  timeout 20 ssh -i "$work/uavhub_copy" -o "UserKnownHostsFile=$work/known" "uavhub-copy@$HOST" id \
    < /dev/null > "$work/said" 2>&1 || true
  refused grep "uid=" "$work/said" # the account runs no command
  age -d -i "$work/uav-key.txt" -o "$work/copy.zip" "$copy"
  laptop manage.py restore_backup "$work/copy.zip" --to "$work/check" | tee "$work/restored"
  grep "made by version $(git rev-parse HEAD | cut -c1-12)" "$work/restored" || fail "the archive does not know its version"
  LAPTOP_DB="sqlite:///$work/check/db.sqlite3" laptop manage.py shell -v0 \
    -c "$("$python" tools/rehearse_site.py digest)" > "$work/opened.txt"
  same "$work/server.txt" "$work/opened.txt" "server and decrypted copy on SQLite"
  [[ -n $(find "$work/check/media" -name '*.webp') ]] || fail "the copy has no photo"

  LAPTOP_DB="sqlite:///$work/check/db.sqlite3" LAPTOP_MEDIA=$work/check/media start_laptop 8001
  "$python" tools/rehearse_site.py visit http://127.0.0.1:8001 "$mail" "$password" "On the laptop"
  stop_laptop
}

step_restore() {
  ARCHIVE=$(newest /srv/uav-hub-backup/archives) DB=uavhub_try DAY=try
  export ARCHIVE DB DAY
  digest > "$work/before.txt"
  guide restore
  guide restore-try-end

  DB=uavhub_3 DAY=restored
  guide restore
  guide restore-switch
  guide uploads
  guide uploads-proof
  sudo stat -c '%A %U:%G %n' /srv/uav-hub/var/media
  digest > "$work/after.txt"
  same "$work/before.txt" "$work/after.txt" "before and after the restore"
  guide restore-start # its backup reads the uploads as uavhub-backup
  visit "$mail" "After the restore" # and this writes one as uavhub
}

step_move() {
  laptop manage.py migrate -v0
  laptop manage.py createcachetable
  laptop manage.py import_model data/model.json
  laptop manage.py import_seed data/seed_state.json
  laptop manage.py createsuperuser --noinput --email invented.owner@metu.edu.tr \
    --first_name Invented --last_name Owner --department EEE
  start_laptop 8002
  "$python" tools/rehearse_site.py visit http://127.0.0.1:8002 invented.owner@metu.edu.tr "$password" "Kanat ölçüsü: ığüşöç İ"
  stop_laptop
  laptop manage.py backup --to "$work/sent"
  laptop manage.py shell -v0 -c "$("$python" tools/rehearse_site.py digest)" > "$work/laptop.txt"

  UPLOAD_KEY=$(cat "$work/uavhub_copy.pub") ARCHIVE=$(newest "$work/sent") DB=uavhub_2 DAY=moved
  export UPLOAD_KEY ARCHIVE DB DAY
  guide upload-account
  sftp -q -b - -i "$work/uavhub_copy" -o "UserKnownHostsFile=$work/known" "uavhub-in@$HOST:/upload" \
    <<< "put $work/sent/$ARCHIVE"
  guide receive
  guide move
  guide uploads
  guide uploads-proof
  digest > "$work/moved.txt"
  same "$work/laptop.txt" "$work/moved.txt" "laptop and server after the move"
  guide after-move
  visit invented.owner@metu.edu.tr "First entry on the server"
  guide close-upload
}

styles() { curl -sS "$site/accounts/login/" | grep -oE '/static/css/tokens\.[0-9a-f]+\.css' | head -n 1; }

step_update() {
  old=$(styles)
  VERSION=v0.0.2 guide update
  new=$(styles)
  [[ -n $old && -n $new && $old != "$new" ]] || fail "the style sheet kept its name: $old, $new"
  expect "$(status "$site$new")" 200 "the new style sheet"
  visit invented.owner@metu.edu.tr "After the update"
  VERSION=v0.0.1 guide update # the way back, without a migration
  expect "$(styles)" "$old" "the old style sheet is back"
  visit invented.owner@metu.edu.tr "After the way back"
}

# The site must refuse to start, and its log must say this.
stays_down() {
  sudo systemctl start --no-block uav-hub.service
  sleep 8
  refused systemctl is-active uav-hub.service
  sudo journalctl -u uav-hub -n 200 -o cat | cat > "$work/why"
  grep -m 1 "$1" "$work/why" || fail "the log does not say: $1"
}

step_accidents() {
  pid=$(systemctl show --property=MainPID --value uav-hub)
  sudo kill -9 "$pid"
  for _ in {1..30}; do
    sleep 1
    now=$(systemctl show --property=MainPID --value uav-hub)
    [[ $now == 0 || $now == "$pid" ]] || break
  done
  [[ $now != 0 && $now != "$pid" ]] || fail "the site did not come back"
  expect "$(status "$site/accounts/login/")" 200 "after the process was killed"

  # Rights that are wrong stop the site, and the log says so. DEPLOY.md, chapter 13.
  sudo systemctl stop uav-hub.socket uav-hub.service
  sudo chmod 755 /srv/uav-hub-backup/archives
  stays_down "The site can read the backups"
  sudo chmod 700 /srv/uav-hub-backup/archives

  # Code that is open to the site's user, although the service itself sees a read-only disk.
  sudo systemctl stop uav-hub.socket uav-hub.service
  sudo chmod o+w /opt/uav-hub/code
  stays_down "The site's user can write to /opt/uav-hub/code"
  refused sudo bash /opt/uav-hub/code/deploy/walls.sh
  cat "$work/refused"
  grep -q "drwxr-xrwx root:root /opt/uav-hub/code" "$work/refused" || fail "the wall does not explain itself"
  sudo chmod o-w /opt/uav-hub/code
  guide again
  expect "$(status "$site/accounts/login/")" 200 "after it was corrected"

  # The sign-in by Linux user, as deploy/postgresql.sql describes it.
  conf=$(dirname "$(sudo -u postgres psql -XAtc 'SHOW hba_file')")
  printf 'uavhub  uavhub  uavhub\nuavhub  uavhub-backup  uavhub\n' | sudo tee -a "$conf/pg_ident.conf"
  sudo sed -i '1i local   all   uavhub   peer map=uavhub' "$conf/pg_hba.conf"
  sudo systemctl reload postgresql
  sudo cp -p /etc/uav-hub/backup.env "$work/backup.env"
  sudo sed -i 's#^DATABASE_URL=.*#DATABASE_URL=postgres://uavhub@/uavhub_2#' /etc/uav-hub/backup.env
  sleep 2
  sudo systemctl start uav-hub-backup.service
  ok "a backup as uavhub-backup, signed in through the map"
  refused sudo -u uavhub-owner psql -X -U uavhub -d uavhub_2 -c 'SELECT 1'
  sudo cp -p "$work/backup.env" /etc/uav-hub/backup.env
}

step_report() {
  sudo journalctl -o cat -u uav-hub -u uav-hub-rules -u uav-hub-backup | cat > "$work/journal"
  refused grep -E "invented\.(admin|owner)@|$password|203\.0\.113\.66|First entry|Kanat" "$work/journal"
  refused sudo grep -rE "$password|First entry|Kanat" /var/log/postgresql
  sudo uav-hub-manage site db_privileges --check
  peak=$(systemctl show --property=MemoryPeak --value uav-hub)
  [[ $peak =~ ^[0-9]+$ ]] || peak=0 # not every systemd knows it
  size=$(sudo du -sm /srv/uav-hub /srv/uav-hub-backup /srv/uav-hub-offsite /opt/uav-hub | tr '\n' ' ')
  {
    echo "### The rehearsal passed"
    echo "- Python $("$python" -V | cut -d' ' -f2), $(sudo -u postgres psql -XAtc 'SHOW server_version' | sed 's/^/PostgreSQL /'), $(nginx -v 2>&1 | cut -d/ -f2 | sed 's/^/nginx /')"
    echo "- Most memory the site used: $((peak / 1048576)) MB"
    echo "- Disk (MB): $size"
  } | tee -a "$GITHUB_STEP_SUMMARY"
}

name=${1:?"Usage: rehearse.sh <step>"}
declare -F "step_$name" > /dev/null || fail "There is no step $name."
"step_$name"
