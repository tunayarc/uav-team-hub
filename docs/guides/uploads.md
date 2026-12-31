# Uploaded files

Photos and datasheet PDFs are stored under `MEDIA_ROOT` with random names and have no public address: `/media/part/<id>/full|thumb/`, `/media/log/<id>/full|thumb/` and `/inventory/documents/<id>/` look the row up and need a signed-in, approved account. A PDF is always a download. A deleted photo or document is no longer served; its file stays.

```bash
python manage.py sweep_media           # report files no row names, and rows without a file
python manage.py sweep_media --delete  # remove the orphan files (audited; --actor names the admin)
```

Files younger than an hour are never treated as orphans, because an upload writes its files before its rows are saved. Run it only with the database and `MEDIA_ROOT` that belong together.
