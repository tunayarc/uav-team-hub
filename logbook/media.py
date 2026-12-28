"""The photos of log entries under MEDIA_ROOT (core.media; LogbookConfig.ready)."""

from core.media import register_paths, register_photos

from .models import LogImage


def live_photo(pk: int) -> LogImage | None:
    return LogImage.objects.live().filter(pk=pk, entry__deleted_at__isnull=True).first()


def stored_paths():
    for file, thumb in LogImage.objects.values_list("file", "thumb"):
        yield file
        yield thumb


def register() -> None:
    register_photos("log", live_photo)
    register_paths(stored_paths)
