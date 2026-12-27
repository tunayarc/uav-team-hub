"""What the inventory stores under MEDIA_ROOT (core.media; InventoryConfig.ready)."""

from core.media import register_paths, register_photos

from .models import PartDocument, PartImage


def live_photo(pk: int) -> PartImage | None:
    return PartImage.objects.live().filter(pk=pk, part_type__deleted_at__isnull=True).first()


def live_document(pk: int) -> PartDocument | None:
    return PartDocument.objects.live().filter(pk=pk, part_type__deleted_at__isnull=True).first()


def stored_paths():
    for file, thumb in PartImage.objects.values_list("file", "thumb"):
        yield file
        yield thumb
    yield from PartDocument.objects.values_list("file", flat=True)


def register() -> None:
    register_photos("part", live_photo)
    register_paths(stored_paths)
