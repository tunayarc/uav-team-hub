"""Run a program as a Linux user who may not enter some folders, on any system and Python.

    python core/tests/closed.py <folder;folder> manage.py check

Python 3.12 and 3.13 raise PermissionError when `Path.is_dir()`, `is_file()` or `exists()`
asks about something in such a folder; 3.14 says False (docs/DECISIONS.md, D107). Here they
always raise, so the tests find it on a newer Python too.
"""

import errno
import os
import runpy
import sys
from pathlib import Path
from stat import S_ISDIR, S_ISREG

SHUT: list[str] = []


def refuse(path, *, itself: bool = False) -> None:
    """Everything below a shut folder; `itself`: also the folder, for reading its list."""
    if not isinstance(path, (str, os.PathLike)):
        return
    name = os.path.normcase(os.path.abspath(path))
    if any(name.startswith(f + os.sep) or (itself and name == f) for f in SHUT):
        raise PermissionError(errno.EACCES, "Permission denied", str(path))


def install() -> None:
    real, real_link = os.stat, os.lstat

    def stat(path, *args, **kwargs):
        refuse(path)
        return real(path, *args, **kwargs)

    def lstat(path, *args, **kwargs):
        refuse(path)
        return real_link(path, *args, **kwargs)

    os.stat, os.lstat = stat, lstat

    def asks(answer):
        def method(self, **kwargs):  # as in Python 3.12: only "it is not there" means False
            try:
                return answer(os.stat(self).st_mode)
            except (FileNotFoundError, NotADirectoryError, ValueError):
                return False

        return method

    Path.is_dir, Path.is_file = asks(S_ISDIR), asks(S_ISREG)
    Path.exists = asks(lambda mode: True)

    def guarded(ask):  # os.path says False on every Python
        def function(path):
            try:
                refuse(path)
            except PermissionError:
                return False
            return ask(path)

        return function

    for name in ("exists", "isdir", "isfile"):
        setattr(os.path, name, guarded(getattr(os.path, name)))

    def hook(event, args):
        if event in ("open", "os.mkdir", "os.remove", "os.rename", "sqlite3.connect"):
            refuse(args[0])
        elif event in ("os.listdir", "os.scandir"):
            refuse(args[0], itself=True)

    sys.addaudithook(hook)


if __name__ == "__main__":
    SHUT += [os.path.normcase(os.path.abspath(f)) for f in sys.argv[1].split(";")]
    install()
    sys.argv = sys.argv[2:]
    sys.path[0] = os.getcwd()
    runpy.run_path(sys.argv[0], run_name="__main__")
