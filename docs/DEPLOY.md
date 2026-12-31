# Deploying UAV Team Hub

For the two people who put the site on a server and look after it. You know Linux; you do not need to know this project.

- **Must** means: without it the site is not safe, or does not run. **Suggestion** means: our example; use what you know better.
- Every command block can be copied as it is, once the variables at the start of a chapter are set. **You should see** says what a good answer looks like. Stop at the first other answer.
- The commands are for Ubuntu 24.04 with systemd, nginx and PostgreSQL on the same machine. A rehearsal runs these blocks, taken from this file, on a fresh Ubuntu machine (`tools/rehearse.sh`). On another system the musts stay and the commands change.
- The files in [`deploy/`](../deploy) are examples. Read them before you run them; they are short.

Chapters: [1 What you get](#1-what-you-get-and-what-it-needs) · [2 Musts](#2-the-musts-on-one-page) · [3 Settings](#3-every-setting) · [4 Install](#4-install-with-an-empty-database) · [5 Start](#5-start-the-site) · [6 Real data](#6-move-the-real-data) · [7 Updates](#7-updates-and-the-way-back) · [8 Backups and restore](#8-backups-and-restore) · [9 Tunay's copy](#9-the-copy-elsewhere-for-tunay-on-windows) · [10 Checks](#10-checks-after-deployment) · [11 New address](#11-a-new-address) · [12 Suggestions](#12-suggestions) · [13 When it does not start](#13-when-it-does-not-start)

## 1. What you get and what it needs

A Django site for 10 people: server-rendered pages, one PostgreSQL database, a folder of uploaded photos and PDFs. Nothing runs in the background except one nightly job.

```text
browser ── https ── nginx ── /run/uav-hub.sock ── gunicorn (user uavhub) ── PostgreSQL (user uavhub)
                      └── /srv/uav-hub/static     └── /srv/uav-hub/var/media

every night: rule checks, then the backup (user uavhub-backup) ── /srv/uav-hub-backup/archives
             └── the same archive, encrypted ── /srv/uav-hub-offsite/outbox ── Tunay fetches it
```

| | Must | Our example, tested |
|---|---|---|
| System | 64-bit Linux, Python 3.12 or newer | Ubuntu 24.04 |
| Database | PostgreSQL 14 or newer, two database users of our own, `pg_dump` of the same version or newer | PostgreSQL 16 |
| Web server | https; sets the visitor's address, host and protocol itself; lets 41 MB through | nginx |
| App server | any that runs WSGI | gunicorn 27, 2 processes with 4 threads |
| Mail | SMTP with TLS; a sender your domain allows. Without mail nobody can confirm an address or reset a password | any provider |
| Address | a host name of its own, not a path below another site | `uav.example.org` |

**Four Linux users**, each with only what it needs:

| User | What it does | What it must not be able to do |
|---|---|---|
| `root` | owns the code and the settings files, starts services | run the site or its commands |
| `uavhub` | runs the site; owns the uploads | change the code; open the backups; read the owner's password |
| `uavhub-owner` | `migrate`, `db_privileges`, restores; owns the static files | it runs only when you call it |
| `uavhub-backup` | makes the backups; reads the uploads through the group `uavhub` | change the uploads |

**Two database users:** `uavhub_owner` owns the tables. `uavhub` runs the site and reads for the backup; with audit events it can only read and add.

## 2. The musts on one page

The site checks what it can and refuses to start with a sentence that names the problem. It cannot check the ones marked with ✋: please look at those twice.

1. **https only**, with a valid certificate. ✋
2. **Only the web server reaches the app:** a socket, or a local port that no other site on the machine can use. ✋ Whoever reaches it directly can claim any address.
3. **The web server sets** `Host`, `X-Real-IP` and `X-Forwarded-Proto` **itself**, over whatever the visitor sent. ✋ The audit trail and the sign-in limits rely on it.
4. **The site runs as a user of its own**, never as root, and cannot write to its code.
5. **The uploads and the backups are in no folder that the web server serves.** ✋
6. **Secrets are made on the server.** They travel in no message and no git repository. ✋
7. **The password of `uavhub_owner`** is in a file that `uavhub` cannot read. ✋ With it, a break-in could change the audit trail after all.
8. **`db_privileges` after every `migrate`.** Without it the site does not start.
9. **A backup every night, by a Linux user of its own**, into a folder that the site can neither read nor change.
10. **The encrypted copy for Tunay** goes out every night, and one restore was tried before the real data arrives. ✋
11. **Tunay's private keys stay with Tunay.** ✋ You get the two public halves only.

## 3. Every setting

A server reads settings from the environment of the process only; a file `.env` in the code folder is ignored. `deploy/make-env.sh` writes three files from the templates in `deploy/settings/`: `site.env` for the site, `owner.env` and `backup.env` for the jobs, all readable by root only. systemd hands them over.

| Setting | | What it does, and what happens when it is wrong |
|---|---|---|
| `SITE_ENV` | must | `production`. Without it nothing starts. |
| `SECRET_KEY` | must | Signs sessions and links. 50 characters or more, made on the server. With an example or a short key the site does not start. A new key signs everybody out; passwords stay. |
| `ALLOWED_HOSTS` | must | The site's full name, e.g. `uav.example.org`. No pattern, no IP address. A visitor under another name gets error 400. |
| `DATABASE_URL` | must | `postgres://user:password@127.0.0.1:5432/database`. In a password write `@ : / # %` as `%40 %3A %2F %23 %25`. |
| `VAR_DIR` | must | The folder the site writes to, outside the code. It belongs to `uavhub`. |
| `BACKUP_DIR` | must | The folder of the archives, outside `VAR_DIR`. The site does not start when it can read or change it. |
| `CLIENT_IP_HEADER` | must | The header with the visitor's address, `X-Real-IP` in our nginx example. If the web server does not send it, every page says "The site is not set up correctly". |
| `EMAIL_HOST` | must | The SMTP server. |
| `DEFAULT_FROM_EMAIL` | must | The sender, on a domain that allows it: `UAV Team Hub <noreply@uav.example.org>`. |
| `EMAIL_HOST_USER` | usual | The sign-in at the mail service. |
| `EMAIL_HOST_PASSWORD` | usual | Its password. |
| `EMAIL_PORT` | optional | Default 587, or 465 with `EMAIL_USE_SSL`. |
| `EMAIL_USE_TLS` | optional | Default on: STARTTLS on port 587. Off is accepted only for a mail server on this machine. |
| `EMAIL_USE_SSL` | optional | `True` for port 465. Then leave `EMAIL_USE_TLS` out. |
| `EMAIL_BACKEND` | optional | Leave it out: SMTP. |
| `STATIC_ROOT` | optional | Where `collectstatic` writes and the web server reads. Default: `staticfiles` in `VAR_DIR`. |
| `MEDIA_ROOT` | optional | The uploads. Default: `media` in `VAR_DIR`. If you set it, set it in `site.env` and in `backup.env`. |
| `COMMANDS_ONLY` | jobs only | `True` in `owner.env` and `backup.env`: these jobs need no secret key and no mail password. The site does not start with it. |
| `POSTGRESQL_BIN` | optional | The folder with `pg_dump` and `pg_restore`, if the PATH does not have the right version. |
| `GOOGLE_CLIENT_ID` | see right | "Sign in with Google". A must once a member has signed up with Google; until both values are set, the button is hidden. |
| `GOOGLE_CLIENT_SECRET` | see right | The second half. Redirect address: `https://<the site's name>/accounts/google/login/callback/` |
| `SECURE_HSTS_SECONDS` | optional | How long browsers remember "https only". Default 3600. After a week of working https set 604800, later 31536000. |
| `ADMIN_URL` | optional | The path of Django's admin pages. Default `admin/`. |
| `DEBUG` | never | On, the site does not start: it would show code and data to visitors. |
| `ACCOUNT_DEFAULT_HTTP_PROTOCOL` | never | For a laptop only. On a server links in mails always use https. |

## 4. Install, with an empty database

**Must:** do this first with an empty database, as a trial. The real data comes in chapter 6, into a new database, once chapter 10 passes.

Set these in your shell; the blocks below use them. Take the newest version from [`RELEASES.md`](RELEASES.md).

<!-- by hand: your values -->
```bash
HOST=uav.example.org                                    # the site's name
VERSION=v1.0.1                                          # the version to install
REPO=git@github.com:tunayarc/uav-team-hub.git
```

**4.1 Packages** (suggestion: your versions may already be there)

<!-- run: packages -->
```bash
sudo apt-get update -q
sudo apt-get install -y -q python3-venv postgresql nginx git openssl age acl openssh-server
python3 -c 'import sys; print("Python", sys.version.split()[0]); assert sys.version_info >= (3, 12)'
```

You should see at the end `Python 3.12` or higher.

**4.2 Users and folders** (must: separate users; the names are ours)

Our folders go into `/opt` and `/srv`. These two belong to the whole server, and whoever can write to them can replace everything below them. So look first; this changes nothing:

<!-- run: look -->
```bash
stat -L -c '%A %U:%G %n' /opt /srv
getfacl --absolute-names /opt /srv
open=$(find -H /opt /srv -maxdepth 0 '(' ! -user root -o -perm /022 ')')
if [ -z "$open" ]; then echo "ok: only root can change them"; else echo "NOT SAFE:" $open; fi
```

You should see `drwxr-xr-x root:root` twice and `ok: only root can change them`. That is normal. **Then change nothing and go on with "The users" below.**

**If you see `NOT SAFE`,** somebody opened the folder, perhaps on purpose for another project. **Must:** only root can change both, or the site does not start or fails the proof in 5.4. How you get there is your decision:

- **Recommended: check the other projects, then close the folder.**
  - *What can break:* a program, a deploy script or a person that is not root and creates, renames or deletes something **directly** in `/opt` or `/srv`. What they do inside a folder of their own, such as `/srv/shop`, goes on as before.
  - *How to check:* `ls -la /opt /srv` shows what lies there and who owns it. Look at how each of those projects is updated, and at its cron jobs. If one needs the right, give it a folder of its own first.
- **Another path that only root can change.** Possible, but not simple: the two paths stand in about a dozen files of `deploy/` and in most blocks of this guide, and files that you edit in the code folder stop the next update. If you need this, stop here and tell Tunay; it should be changed in the repository, not on your server.
- If neither fits, a VPS of its own is the clean way (chapter 12).

Only after that check, and only if you saw `NOT SAFE`. The first line keeps the old owner, rights and ACL:

<!-- run: close-top -->
```bash
sudo sh -c 'umask 077; test -e /root/opt-srv-before.acl || getfacl --absolute-names /opt /srv > /root/opt-srv-before.acl'
sudo chown root /opt /srv
sudo chmod go-w /opt /srv
```

Run the first block again; now it says `ok`. If another project fails afterwards, this puts everything back as it was, and the site has to wait:

<!-- run: close-top-back -->
```bash
sudo setfacl --restore=/root/opt-srv-before.acl
```

**The users,** and the folders of the site:

<!-- run: users -->
```bash
for user in uavhub uavhub-owner uavhub-backup; do
  sudo useradd --system --user-group --home-dir /nonexistent --shell /usr/sbin/nologin "$user"
done
sudo useradd --system --user-group --home-dir / --shell /usr/sbin/nologin uavhub-copy   # for chapter 9
sudo usermod --append --groups uavhub uavhub-backup                                     # reads the uploads

sudo install -d -o root -g root -m 755 /opt/uav-hub /srv/uav-hub /srv/uav-hub-backup /srv/uav-hub-offsite
sudo setfacl -b /opt/uav-hub /srv/uav-hub /srv/uav-hub-backup /srv/uav-hub-offsite      # nothing inherited
sudo chmod 755 /opt/uav-hub /srv/uav-hub /srv/uav-hub-backup /srv/uav-hub-offsite
sudo install -d -o uavhub        -g uavhub        -m 750  /srv/uav-hub/var
sudo install -d -o uavhub-owner  -g uavhub-owner  -m 755  /srv/uav-hub/static
sudo install -d -o uavhub-owner  -g uavhub-owner  -m 700  /srv/uav-hub/restore
sudo install -d -o uavhub-backup -g uavhub-backup -m 700  /srv/uav-hub-backup/archives
sudo install -d -o uavhub-backup -g uavhub-copy   -m 2750 /srv/uav-hub-offsite/outbox
sudo stat -c '%A %U:%G %n' /srv/uav-hub/* /srv/uav-hub-backup/archives /srv/uav-hub-offsite/outbox
```

You should see:

```text
drwx------ uavhub-owner:uavhub-owner /srv/uav-hub/restore
drwxr-xr-x uavhub-owner:uavhub-owner /srv/uav-hub/static
drwxr-x--- uavhub:uavhub /srv/uav-hub/var
drwx------ uavhub-backup:uavhub-backup /srv/uav-hub-backup/archives
drwxr-s--- uavhub-backup:uavhub-copy /srv/uav-hub-offsite/outbox
```

**4.3 The code** comes over a deploy key that can only read this one repository. Make it on the server:

<!-- by hand: needs GitHub -->
```bash
sudo install -d -m 700 /root/.ssh
sudo ssh-keygen -t ed25519 -N '' -C uav-hub-server -f /root/.ssh/uav-hub-deploy
sudo cat /root/.ssh/uav-hub-deploy.pub
```

Send Tunay the line that starts with `ssh-ed25519`. It is not a secret. Tunay adds it on GitHub under **Settings → Deploy keys**, without "Allow write access". Then:

<!-- run: code -->
```bash
umask 022
sudo git clone -q -c core.sshCommand='ssh -i /root/.ssh/uav-hub-deploy -o IdentitiesOnly=yes' "$REPO" /opt/uav-hub/code
sudo git -C /opt/uav-hub/code checkout -q --detach "$VERSION"
sudo git -C /opt/uav-hub/code log -1 --format='%H %s'
sudo python3 -m venv /opt/uav-hub/venv
sudo /opt/uav-hub/venv/bin/pip install -q --only-binary :all: -r /opt/uav-hub/code/requirements.txt
sudo chown -R root:root /opt/uav-hub
sudo setfacl -R -b /opt/uav-hub
sudo chmod -R u=rwX,go=rX /opt/uav-hub
sudo ln -sfn /opt/uav-hub/code/deploy/manage.sh /usr/local/bin/uav-hub-manage
```

You should see one line with a long number, the commit. Compare it with the commit of that tag on GitHub.

**Must:** the three lines with `/opt/uav-hub` at their end. They give the code and the Python packages to root, and everybody else may only read them, whatever umask or inherited rights (ACL) this server has.

**4.4 The database and the settings.** Nothing here changes the PostgreSQL server or another database on it.

<!-- run: database -->
```bash
cd /opt/uav-hub/code
sudo -u postgres psql -X -v ON_ERROR_STOP=1 -f deploy/postgresql.sql
sudo bash deploy/make-env.sh "$HOST"
```

You should see `CREATE ROLE` twice, `CREATE DATABASE`, a few `ALTER ROLE`, `GRANT` and `REVOKE`, and three file names in `/etc/uav-hub`. If your PostgreSQL does not listen on `127.0.0.1:5432`, correct `DATABASE_URL` in the three files. A sign-in without passwords is possible too: `deploy/postgresql.sql` says how.

Now the mail settings, by hand (`EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`):

<!-- by hand: an editor -->
```bash
sudo nano /etc/uav-hub/site.env
```

**4.5 The tables.** `uav-hub-manage` runs a command of the site as the right user with the right settings: `site`, `owner` or `backup`.

<!-- run: tables -->
```bash
sudo uav-hub-manage owner migrate
sudo uav-hub-manage owner createcachetable
sudo uav-hub-manage owner db_privileges
sudo uav-hub-manage owner collectstatic --noinput
sudo uav-hub-manage site db_privileges --check
sudo uav-hub-manage site check --deploy
```

You should see many lines ending in `OK`, then `uavhub has its rights on … tables`, `… static files copied`, `uavhub has exactly the rights it needs: audit events, add and read`, and `System check identified no issues`.

**4.6 The starting data and the first admin** (for the trial; the real data brings its own)

<!-- run: imports -->
```bash
sudo uav-hub-manage site import_model data/model.json
sudo uav-hub-manage site import_seed data/seed_state.json
```

You should see `Imported.` and `Inventory: added 8 parts …`.

<!-- by hand: it asks for a name and a password -->
```bash
sudo uav-hub-manage site createsuperuser
```

## 5. Start the site

**5.1 The app** (must: only the web server can open the socket. Suggestion: systemd and gunicorn)

If your web server does not run as `www-data`, correct `SocketUser` in `uav-hub.socket` first.

<!-- run: services -->
```bash
cd /opt/uav-hub/code/deploy
sudo install -m 644 uav-hub.socket uav-hub.service uav-hub-rules.service uav-hub-backup.service uav-hub-backup.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now uav-hub.socket uav-hub.service
sudo systemctl --no-pager --lines=5 status uav-hub.service
```

You should see `active (running)`. If not: `sudo journalctl -u uav-hub -n 30` has one sentence that says what is wrong.

**5.2 The certificate** (must: https. Suggestion: Let's Encrypt)

<!-- by hand: needs your DNS and an address for the certificate -->
```bash
sudo apt-get install -y certbot python3-certbot-nginx
sudo certbot certonly --nginx -d "$HOST"
```

**5.3 The web server** (must: the four `proxy_set_header` lines, 41 MB, `/static/` only. Suggestion: nginx)

<!-- run: webserver -->
```bash
cd /opt/uav-hub/code/deploy
sed "s/uav\.example\.org/$HOST/g" nginx.conf | sudo tee /etc/nginx/sites-available/uav-hub > /dev/null
sudo ln -sfn /etc/nginx/sites-available/uav-hub /etc/nginx/sites-enabled/uav-hub
sudo nginx -t
sudo systemctl reload nginx
curl -sS -o /dev/null -w '%{http_code} %{redirect_url}\n' "https://$HOST/"
```

You should see `test is successful`, then `302 https://…/accounts/login/?next=/`. Open the address in a browser and sign in.

- If another site on this machine answers for unknown names, that stays as it is.
- With Cloudflare or another proxy in front, `$remote_addr` is that proxy. Then nginx must first learn the visitor's address (`real_ip_header`, with the proxy's address ranges).

**5.4 Prove the walls** (must)

<!-- run: walls -->
```bash
sudo bash /opt/uav-hub/code/deploy/walls.sh
```

You should see eleven lines that start with `ok`. A line with `NOT SAFE` is followed by the umask, the rights and the ACL of the path and of every folder above it. For something in `/opt/uav-hub`, run the three lines with `/opt/uav-hub` at their end from 4.3 again; for a folder of ours in `/srv`, the block "The users" of 4.2 from the first `sudo install` on; for `/opt` or `/srv` itself, read 4.2 before you change it. Then try again. Do not go on before all eleven are `ok`.

Then set up the nightly backup (chapter 8) and Tunay's copy (chapter 9), and work through chapter 10.

## 6. Move the real data

**Must:** chapter 10 has passed with the empty database, and one restore was tried (chapter 8.3).

From step 1 on nobody enters anything on Tunay's laptop. Its data stays there for 30 days as the way back, then it is deleted.

**6.1 Tunay**, on the laptop, with the version that runs on the server: stop the site, then

<!-- by hand: on Tunay's laptop -->
```powershell
python manage.py backup
```

It prints the file and its SHA-256.

**6.2 An account for one upload.** Tunay sends the public line of an SSH key; it is not a secret.

<!-- by hand: your values -->
```bash
UPLOAD_KEY='ssh-ed25519 AAAA… tunay'
```

<!-- run: upload-account -->
```bash
sudo useradd --system --user-group --home-dir / --shell /usr/sbin/nologin uavhub-in
sudo install -d -o root      -g root      -m 755 /srv/uav-hub-in
sudo setfacl -b /srv/uav-hub-in
sudo chmod 755 /srv/uav-hub-in
sudo install -d -o uavhub-in -g uavhub-in -m 700 /srv/uav-hub-in/upload
echo "$UPLOAD_KEY" | sudo tee /etc/ssh/uavhub-in.keys > /dev/null
sudo chmod 644 /etc/ssh/uavhub-in.keys
sudo install -m 644 /opt/uav-hub/code/deploy/sshd.conf /etc/ssh/sshd_config.d/uav-hub.conf
sudo sshd -t
sudo systemctl reload ssh
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

You should see one line with `SHA256:…`, the server's fingerprint. **Must:** read it to Tunay on a call. If your server limits who may sign in (`AllowUsers`, `AllowGroups`), add `uavhub-in` and `uavhub-copy` there.

**6.3 Tunay sends the file** and compares the fingerprint that is shown with the one from the call:

<!-- by hand: on Tunay's laptop -->
```powershell
sftp -i $HOME\.ssh\uavhub_copy uavhub-in@uav.example.org:/upload
```

At `sftp>` type `put var/backups/uav-hub-….zip` with the real name, then `bye`.

**6.4 On the server.** Set the name of the archive and a name for the new database:

<!-- by hand: your values -->
```bash
ARCHIVE=uav-hub-20270115T180000Z.zip
DB=uavhub_2
DAY=$(date +%F-%H%M)
```

<!-- run: receive -->
```bash
sudo sha256sum "/srv/uav-hub-in/upload/$ARCHIVE"
sudo install -o uavhub-owner -g uavhub-owner -m 600 "/srv/uav-hub-in/upload/$ARCHIVE" /srv/uav-hub/restore/archive.zip
```

**Must:** compare the SHA-256 with Tunay's. Then fill the new database. The site still uses the old one:

<!-- run: move -->
```bash
sudo systemctl stop uav-hub.socket uav-hub.service
sudo -u postgres psql -X -v ON_ERROR_STOP=1 -v db="$DB" -f /opt/uav-hub/code/deploy/database.sql
sudo uav-hub-manage owner restore_backup /srv/uav-hub/restore/archive.zip --to "/srv/uav-hub/restore/$DAY"
sudo sed -i "s#^\(DATABASE_URL=.*/\)[a-z0-9_]*\$#\1$DB#" /etc/uav-hub/site.env /etc/uav-hub/owner.env /etc/uav-hub/backup.env
sudo uav-hub-manage owner migrate
sudo uav-hub-manage owner createcachetable
sudo uav-hub-manage owner move_database --from "/srv/uav-hub/restore/$DAY/db.sqlite3"
sudo uav-hub-manage owner db_privileges
```

You should see `… rows moved, and every value compared.` If it says something else, nothing was moved: go back with the `sed` line and `DB=uavhub`.

**6.5 The uploads** belong to `uavhub-owner` now. Do chapter **8.4**; it gives them to the site. Then:

<!-- run: after-move -->
```bash
sudo uav-hub-manage site check_rules
sudo systemctl start uav-hub.socket uav-hub.service
sudo systemctl start uav-hub-backup.service
```

Tunay signs in with the usual password and looks at the newest entries and a photo.

**6.6 Clean up** (must): the upload account goes now; the unpacked copy goes too, once the first backup of the new database was restored once.

<!-- run: close-upload -->
```bash
sudo userdel uavhub-in
sudo rm -r /srv/uav-hub-in /etc/ssh/uavhub-in.keys
sudo rm /srv/uav-hub/restore/archive.zip
sudo rm -r "/srv/uav-hub/restore/$DAY"
```

*Without SFTP:* the archive encrypted with `gpg --symmetric` (it comes with Git for Windows) on a USB stick, handed over in person; the passphrase is said, never written in a message. **Never** through git, a chat app, e-mail or a cloud drive: the archive holds e-mail addresses and password hashes.

## 7. Updates and the way back

Read the entry in [`RELEASES.md`](RELEASES.md) first. It says whether there is a migration, a new setting, or something to do by hand. The site is away for about a minute.

<!-- by hand: your values -->
```bash
VERSION=v1.0.2                                          # an example: the version you update to
```

<!-- run: update -->
```bash
umask 022
sudo systemctl start uav-hub-backup.service
sudo git -C /opt/uav-hub/code log -1 --format='before: %H %D'
sudo git -C /opt/uav-hub/code fetch -q --tags origin
sudo systemctl stop uav-hub.socket uav-hub.service
sudo git -C /opt/uav-hub/code checkout -q --detach "$VERSION"
sudo git -C /opt/uav-hub/code log -1 --format='now: %H %D'
sudo /opt/uav-hub/venv/bin/pip install -q --only-binary :all: -r /opt/uav-hub/code/requirements.txt
sudo chown -R root:root /opt/uav-hub
sudo setfacl -R -b /opt/uav-hub
sudo chmod -R u=rwX,go=rX /opt/uav-hub
sudo uav-hub-manage owner migrate
sudo uav-hub-manage owner createcachetable
sudo uav-hub-manage owner db_privileges
sudo uav-hub-manage owner collectstatic --noinput
sudo uav-hub-manage site check --deploy
sudo systemctl start uav-hub.socket uav-hub.service
curl -sS -o /dev/null -w '%{http_code}\n' "https://$HOST/accounts/login/"
sudo bash /opt/uav-hub/code/deploy/walls.sh
```

You should see the new version after `now:`, no error, `200`, and eleven lines that start with `ok`. The backup is a must: if it fails, stop there. The three lines with `/opt/uav-hub` at their end are a must too: new files get the right owner and rights again (4.3).

**The way back.** Set `VERSION` to the one from the line `before:`.

- The release note says **no migration:** run the same block again with the old version.
- It says **migration:** restore the backup from before the update as well (8.3), after the checkout of the old version. What was entered since is lost.

## 8. Backups and restore

**What is in an archive:** the database, every uploaded file, and a list of checksums; not the settings, not who is signed in. The database is in it twice, from the same moment: as a PostgreSQL dump for this server, and as an SQLite copy that opens on a laptop. An archive gets its name only after it was read back and compared. The newest 10 stay, and the newest of each of the last 6 months.

**Keep `/etc/uav-hub/site.env` in your password manager** (suggestion). Without it you can make a new one; only the Google and mail settings are work.

**8.1 The nightly job** (must). It needs Tunay's public key first (9.1): one line that starts with `age1`.

<!-- by hand: your values -->
```bash
OFFSITE_KEY='age1…'
```

<!-- run: nightly -->
```bash
echo "$OFFSITE_KEY" | sudo tee /etc/uav-hub/offsite.pub > /dev/null
sudo chmod 644 /etc/uav-hub/offsite.pub
sudo systemctl enable --now uav-hub-backup.timer
sudo systemctl start uav-hub-backup.service
sudo journalctl -u uav-hub-backup -n 8 --no-pager -o cat
sudo ls -l /srv/uav-hub-backup/archives /srv/uav-hub-offsite/outbox
systemctl list-timers uav-hub-backup.timer --no-pager
```

You should see `read back and verified`, `Encrypted: …`, one `.zip` that belongs to `uavhub-backup`, one `.zip.age` with the group `uavhub-copy`, and the time of the next run.

**8.2 Know when it fails** (must: somebody looks; suggestion: how). The job ends with an error when anything is wrong, so `systemctl is-failed uav-hub-backup` is enough for any monitoring. Tunay's fetch script complains when the newest copy is older than two days.

**8.3 Restore.** Into a new database and a new folder; nothing is overwritten. Try it once before the real data arrives (must), then every few months. Use only archives this site made itself: a PostgreSQL dump can run SQL.

<!-- by hand: your values; sudo ls /srv/uav-hub-backup/archives -->
```bash
ARCHIVE=uav-hub-20270115T013000Z.zip
DB=uavhub_3                                             # a name that is not in use yet
DAY=$(date +%F-%H%M)
```

<!-- run: restore -->
```bash
sudo install -o uavhub-owner -g uavhub-owner -m 600 "/srv/uav-hub-backup/archives/$ARCHIVE" /srv/uav-hub/restore/archive.zip
sudo -u postgres psql -X -v ON_ERROR_STOP=1 -v db="$DB" -f /opt/uav-hub/code/deploy/database.sql
sudo uav-hub-manage owner restore_backup /srv/uav-hub/restore/archive.zip --to "/srv/uav-hub/restore/$DAY" --database "$DB"
```

You should see `Restored the backup of … and checked it`. **For a try, stop here** and remove it again:

<!-- run: restore-try-end -->
```bash
sudo -u postgres dropdb "$DB"
sudo rm -r /srv/uav-hub/restore/archive.zip "/srv/uav-hub/restore/$DAY"
```

**To go on with the restored data**, stop the site and switch the database in the three files:

<!-- run: restore-switch -->
```bash
sudo systemctl stop uav-hub.socket uav-hub.service
sudo sed -i "s#^\(DATABASE_URL=.*/\)[a-z0-9_]*\$#\1$DB#" /etc/uav-hub/site.env /etc/uav-hub/owner.env /etc/uav-hub/backup.env
sudo uav-hub-manage owner migrate
sudo uav-hub-manage owner createcachetable
sudo uav-hub-manage owner db_privileges
sudo rm /srv/uav-hub/restore/archive.zip
```

**8.4 Give the uploads to the site** (must, after 6.4 and after 8.3). `restore_backup` ran as `uavhub-owner`, so the files belong to that user. The site must write there, and the backup must read there through the group `uavhub`:

<!-- run: uploads -->
```bash
if sudo test -e /srv/uav-hub/var/media; then sudo mv /srv/uav-hub/var/media "/srv/uav-hub/var/media-until-$DAY"; fi
sudo mv "/srv/uav-hub/restore/$DAY/media" /srv/uav-hub/var/media
sudo chown -R uavhub:uavhub /srv/uav-hub/var/media
sudo find /srv/uav-hub/var/media -type d -exec chmod 750 {} +
sudo find /srv/uav-hub/var/media -type f -exec chmod 640 {} +
```

Prove it:

<!-- run: uploads-proof -->
```bash
cd /
sudo -u uavhub sh -c 'touch /srv/uav-hub/var/media/.try && rm /srv/uav-hub/var/media/.try' && echo "ok: the site can write"
unreadable=$(sudo -u uavhub-backup find /srv/uav-hub/var/media ! -readable | wc -l)
test "$unreadable" = 0 && echo "ok: the backup can read everything"
if sudo -u uavhub-backup touch /srv/uav-hub/var/media/.try 2> /dev/null; then echo "NOT SAFE: the backup can write"; false; else echo "ok: the backup cannot write"; fi
```

You should see three times `ok`. Then start the site, make a new backup, and look at the newest entries and a photo:

<!-- run: restore-start -->
```bash
sudo systemctl start uav-hub.socket uav-hub.service
sudo systemctl start uav-hub-backup.service
```

The old database and the folder `media-until-…` are the way back. Remove both after a few weeks: `sudo -u postgres dropdb uavhub_2`, `sudo rm -r /srv/uav-hub/var/media-until-…`.

## 9. The copy elsewhere, for Tunay, on Windows

**Why:** whoever has root on the server can change everything there, the archives too. This copy is out of its reach. Only Tunay can open it.

All commands go into PowerShell, one at a time. In place of `uav.example.org` put the site's name.

**9.1 Once: the keys**

1. Install `age`, then close PowerShell and open it again:

   ```powershell
   winget install FiloSottile.age
   ```

2. Make the key that opens the copies:

   ```powershell
   age-keygen -o $HOME\uav-key.txt
   ```

   You see `Public key: age1…`. **Send that line to the people who run the server**, and compare it with them on a call. The file `uav-key.txt` never leaves you.

3. Put the text of the file into your password manager as well. Without it no copy can ever be opened:

   ```powershell
   notepad $HOME\uav-key.txt
   ```

4. Make the key that fetches the copies. Press Enter twice when it asks for a passphrase, so that it also works while you are away; this key can only fetch encrypted files:

   ```powershell
   ssh-keygen -t ed25519 -f $HOME\.ssh\uavhub_copy
   ```

5. Show its public half and send it too:

   ```powershell
   Get-Content $HOME\.ssh\uavhub_copy.pub
   ```

**On the server** the two of you add it:

<!-- by hand: your values -->
```bash
COPY_KEY='ssh-ed25519 AAAA… tunay'
```

<!-- run: copy-account -->
```bash
echo "$COPY_KEY" | sudo tee /etc/ssh/uavhub-copy.keys > /dev/null
sudo chmod 644 /etc/ssh/uavhub-copy.keys
sudo install -m 644 /opt/uav-hub/code/deploy/sshd.conf /etc/ssh/sshd_config.d/uav-hub.conf
sudo sshd -t
sudo systemctl reload ssh
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

They read you the fingerprint, `SHA256:…`, on a call.

6. Connect once. Type `yes` only if the fingerprint is the one from the call, then `bye`:

   ```powershell
   sftp -i $HOME\.ssh\uavhub_copy uavhub-copy@uav.example.org
   ```

**9.2 Every week: fetch** (must)

1. Go to the project folder:

   ```powershell
   cd $HOME\Documents\uav-team-hub
   ```

2. Fetch everything that is new:

   ```powershell
   powershell -ExecutionPolicy Bypass -File tools\fetch_copies.ps1 -Server uav.example.org -Folder $HOME\uav-copies
   ```

   You see `Fetched uav-hub-….zip.age` and how many are new. A copy you already have is never overwritten. If it says that the newest copy is old, tell the people who run the server.

*Suggestion:* let Windows do it every Sunday evening. Four commands, once:

```powershell
$do = New-ScheduledTaskAction -Execute powershell.exe -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$HOME\Documents\uav-team-hub\tools\fetch_copies.ps1`" -Server uav.example.org -Folder `"$HOME\uav-copies`""
```

```powershell
$when = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Sunday -At 19:00
```

```powershell
$how = New-ScheduledTaskSettingsSet -StartWhenAvailable
```

```powershell
Register-ScheduledTask -TaskName "UAV copies" -Action $do -Trigger $when -Settings $how
```

You will not see an error of a scheduled task, so step 2 of the monthly check looks at the date. Delete old copies by hand when you like; keep one of each month.

**9.3 Every month: open the newest copy** (must). A copy that was never opened is not a backup. Your own site on the laptop, its database and its `.env` are not touched.

1. Open a **new** PowerShell window and go to the project folder:

   ```powershell
   cd $HOME\Documents\uav-team-hub
   ```

2. Look at the newest copy. Its date should be from this week:

   ```powershell
   $copy = Get-ChildItem $HOME\uav-copies\*.age | Sort-Object Name | Select-Object -Last 1; $copy.Name
   ```

3. Make a folder for the check:

   ```powershell
   mkdir $HOME\uav-check
   ```

4. Decrypt it:

   ```powershell
   age -d -i $HOME\uav-key.txt -o $HOME\uav-check\copy.zip $copy.FullName
   ```

   No message means that it worked.

5. Turn on Python's environment:

   ```powershell
   .venv\Scripts\Activate.ps1
   ```

6. Let Python read and write UTF-8:

   ```powershell
   $env:PYTHONUTF8 = "1"
   ```

7. Unpack and check the archive:

   ```powershell
   python manage.py restore_backup $HOME\uav-check\copy.zip --to $HOME\uav-check\site
   ```

   You see `Restored the backup of …`. It also prints two lines for `.env`: **do not use them** for a check. The next two commands do the same for this window only.

8. ```powershell
   $env:DATABASE_URL = "sqlite:///" + "$HOME\uav-check\site\db.sqlite3".Replace("\", "/")
   ```

9. ```powershell
   $env:MEDIA_ROOT = "$HOME\uav-check\site\media"
   ```

10. **Make sure that this window uses the copy.** The answer must contain `uav-check`. If it does not, close the window and start again at step 1:

    ```powershell
    python manage.py shell -v0 -c "from django.db import connection; print(connection.settings_dict['NAME'])"
    ```

11. Bring the copy up to date with the code on your laptop:

    ```powershell
    python manage.py migrate
    ```

    If the code is older than the server's, run `git pull` first; step 7 shows the server's version.

12. Start the site:

    ```powershell
    python manage.py runserver 127.0.0.1:8001
    ```

13. Open http://127.0.0.1:8001/ and sign in with your password for the real site (not with Google). Look at the newest log entry, a photo, and the Activity page.

14. Press Ctrl+C, **close the window**, and delete the unpacked data in a new one. It is not encrypted:

    ```powershell
    Remove-Item -Recurse $HOME\uav-check
    ```

**9.4 If the server is lost**

- **To go on working at once:** do 9.3 up to step 13, but with a folder that stays, such as `$HOME\uav-site`, and do not delete it. Then put the two lines that step 7 prints into `.env`, so that the site always starts with this data. It runs on your laptop only.
- **For a new server:** the decrypted `copy.zip` is a complete archive. Send it as in 6.2 and 6.3 and take it over with the first block of 6.4. Then restore it as in 8.3, from the line with `psql` on: the PostgreSQL dump is inside it. If the team worked on the laptop meanwhile, make a new archive there with `python manage.py backup` and follow all of chapter 6.

## 10. Checks after deployment

<!-- run: checks -->
```bash
code() { curl -sS -o /dev/null -w '%{http_code} %{redirect_url}\n' "$@"; }
echo "1. http leads to https:        $(code "http://$HOST/")"
echo "2. photos need a sign-in:      $(code "https://$HOST/media/log/1/full/")"
echo "3. the backups are not served: $(code --path-as-is "https://$HOST/static/../var/media/")"
curl -sSI "https://$HOST/accounts/login/" | grep -iE '^(content-security-policy|strict-transport-security|x-frame-options)'
sudo uav-hub-manage site db_privileges --check
sudo uav-hub-manage site check --deploy
sudo bash /opt/uav-hub/code/deploy/walls.sh
```

You should see `301 https://…`, `302 https://…/accounts/login/…`, `404`, three headers, no issue, and eleven lines that start with `ok`.

By hand:

- [ ] Another host name that points to this machine does not show the site.
- [ ] An admin changes something: **Activity** shows the address of that person, not the server's.
- [ ] "Forgot your password?" sends a mail that arrives, also at a `@metu.edu.tr` address, and its link starts with `https://`.
- [ ] Six photos can be uploaded in one log entry.
- [ ] Google sign-in works, if you use it.
- [ ] The machine restarts, and the site comes back by itself.
- [ ] The nightly job ran, Tunay fetched the copy and opened it (9.3).

## 11. A new address

1. DNS and a certificate for the new name; the new name in the nginx file (5.3).
2. `ALLOWED_HOSTS` and `DEFAULT_FROM_EMAIL` in `site.env`; `sudo systemctl restart uav-hub.service`.
3. The new sender's domain: SPF, DKIM and DMARC, as your mail service says.
4. Google: the new redirect address (chapter 3).
5. A redirect from the old name, so that old links work.
6. Tunay uses the new name in 9.2, and connects once by hand.

Everybody signs in again. Nothing in the database holds the address.

## 12. Suggestions

- **Its own VPS**, if other people have root on this one, if it runs sites that nobody updates, or if its system gets no more security updates. Whoever becomes root through another site reaches everything here too.
- Automatic security updates (`unattended-upgrades`), a firewall that lets in only ssh, http and https, ssh with keys only.
- Something outside the machine that asks for `https://<the site's name>/accounts/login/` every few minutes and writes to you when it does not answer.
- Once a month: `sudo /opt/uav-hub/venv/bin/pip list --outdated`, and tell Tunay about Django and Pillow. Do not update them on the server: the versions are tested together.
- Turn link tracking off at your mail service. It would send the secret links of password resets through another server.

## 13. When it does not start

`sudo journalctl -u uav-hub -n 30` ends with one sentence, `The site does not start. …`, that names the setting or the folder. After you corrected it:

<!-- run: again -->
```bash
sudo systemctl reset-failed uav-hub.socket uav-hub.service
sudo systemctl restart uav-hub.socket uav-hub.service
```

| You see | Usual reason |
|---|---|
| Page "The site is not set up correctly" | The web server does not send `X-Real-IP`, or sends more than one address. |
| Error 400 on every page | The name in the browser is not the one in `ALLOWED_HOSTS`. |
| A redirect without end | The web server does not send `X-Forwarded-Proto: https`. |
| Error 502 | The app does not run: see its log. Or nginx may not open the socket: `SocketUser`. |
| Error 413 without our design | `client_max_body_size` is too small. |

The log holds no form values, addresses or names, on purpose. An error shows its place in the code: send Tunay those lines and what you did.
