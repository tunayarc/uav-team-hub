"""A visitor and a measuring tape for the rehearsal (tools/rehearse.sh). Invented data only.

python tools/rehearse_site.py visit <address> <e-mail> <password> <title> [--forge]
python tools/rehearse_site.py reset <address> <e-mail> <folder with the caught mails>
python tools/rehearse_site.py digest        # Python code for `manage.py shell -c`
"""

import argparse
import io
import mailbox
import re
import sys
import time
from datetime import date

import requests
from PIL import Image

FORGED = "203.0.113.66"

# One line per table: its rows and a hash of every value, the same on SQLite and PostgreSQL.
# Without sessions, and without what a sign-in changes.
DIGEST = """
import hashlib, json
from decimal import Decimal
from django.apps import apps
def plain(v):
    if isinstance(v, Decimal): return str(v.normalize())
    return json.dumps(v, sort_keys=True, default=str)
for m in sorted(apps.get_models(include_auto_created=True), key=lambda m: m._meta.db_table):
    if m._meta.proxy or m._meta.app_label == "sessions": continue
    names = [f.attname for f in m._meta.concrete_fields if f.attname != "last_login"]
    h, n = hashlib.sha256(), 0
    for row in m._base_manager.order_by("pk").values_list(*names):
        h.update("|".join(map(plain, row)).encode()); n += 1
    print(m._meta.db_table, n, h.hexdigest()[:16])
"""


class Visitor:
    def __init__(self, address: str, forge: bool = False):
        self.address, self.http = address.rstrip("/"), requests.Session()
        if forge:  # what a visitor may send to pretend to be somewhere else
            names = ("X-Real-IP", "X-Forwarded-For", "X-Forwarded-Host", "Forwarded")
            self.http.headers.update(dict.fromkeys(names, FORGED))

    def get(self, path: str, status: int = 200) -> requests.Response:
        found = self.http.get(self.address + path, timeout=30)
        assert found.status_code == status, f"{path}: {found.status_code}, not {status}"
        return found

    def post(self, path: str, data: dict, files=None) -> requests.Response:
        token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', self.get(path).text)[1]
        return self.http.post(
            self.address + path,
            {"csrfmiddlewaretoken": token} | data,
            files=files,
            headers={"Referer": self.address + path},
            timeout=60,
        )

    def sign_in(self, email: str, password: str) -> None:
        there = self.post("/accounts/login/", {"login": email, "password": password})
        assert there.status_code == 200 and "/accounts/" not in there.url, there.url


def photo() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (640, 480), "steelblue").save(out, "JPEG")
    return out.getvalue()


def visit(address: str, email: str, password: str, title: str, forge: bool) -> None:
    """Sign in, save an entry with a photo, find both again, and look at the audit trail."""
    me = Visitor(address, forge)
    me.sign_in(email, password)
    form = {"type": "decision", "title": title, "text": "Invented.", "date": date.today()}
    form |= {f"{a}-{b}_FORMS": "0" for a in "mi" for b in ("TOTAL", "INITIAL")}
    saved = me.post("/log/new/", form, {"photos": ("p.jpg", photo(), "image/jpeg")})
    assert saved.status_code == 200 and title in saved.text, f"not saved: {saved.status_code}"
    number = re.search(r"/media/log/(\d+)/thumb/", me.get("/log/").text + saved.text)
    assert number, "no photo on the log page"
    shown = me.get(f"/media/log/{number[1]}/full/")
    assert shown.headers["Content-Type"] == "image/webp"
    for path in ("/", "/analysis/", "/inventory/", "/rules/", "/score/", "/calendar/", "/admin/"):
        me.get(path)
    trail = me.get("/activity/").text
    assert title in trail and FORGED not in trail
    if forge:
        assert "127.0.0.1" in trail, "the trail does not show the visitor's address"
        code = Visitor(address).http.get(address + shown.request.path_url, timeout=30)
        assert "/accounts/login/" in code.url, "a photo opens without a sign-in"
    print(f"ok: signed in, saved '{title}' with a photo, and found both again")


def reset(address: str, email: str, folder: str) -> None:
    """Ask for a new password; the mail arrives, and its link is https and opens."""
    me = Visitor(address)
    me.post("/accounts/password/reset/", {"email": email})
    for _ in range(20):
        links = [
            link
            for mail in mailbox.Maildir(folder, create=False)
            for part in mail.walk()
            if part.get_content_type() == "text/plain"
            for link in re.findall(
                r"https?://\S+/password/reset/key/\S+", part.get_payload(decode=True).decode()
            )
        ]
        if links:
            break
        time.sleep(1)
    assert links and links[-1].startswith(address + "/"), "no mail, or a link without https"
    opened = me.http.get(links[-1], timeout=30)
    assert opened.status_code == 200 and "password" in opened.text.lower()
    print("ok: the reset mail arrived and its link opens")
    with open("/tmp/rehearsal/reset-key", "w", encoding="ascii") as out:
        out.write(links[-1].rstrip("/").rsplit("/", 1)[1])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("what", choices=("visit", "reset", "digest"))
    parser.add_argument("rest", nargs="*")
    parser.add_argument("--forge", action="store_true")
    options = parser.parse_args()
    if options.what == "digest":
        sys.stdout.write(DIGEST)
    elif options.what == "visit":
        visit(*options.rest, forge=options.forge)
    else:
        reset(*options.rest)
