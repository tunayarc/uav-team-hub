"""Read-only: the model is edited in data/model.json and imported (D51); owners are
set on the Architecture page, where every change is audited."""

from django.contrib import admin

from core.admin_readonly import ReadOnlyAdmin

from . import models


@admin.register(models.Node)
class NodeAdmin(ReadOnlyAdmin):
    list_display = ("key", "label", "layer", "kind", "state", "owner_subteam", "retired_at")
    list_filter = ("layer", "kind", "owner_subteam")
    search_fields = ("key", "search_text")


@admin.register(models.Edge)
class EdgeAdmin(ReadOnlyAdmin):
    list_display = ("layer", "source", "target", "label", "owner_subteam", "retired_at")
    list_filter = ("layer",)


@admin.register(models.Requirement)
class RequirementAdmin(ReadOnlyAdmin):
    list_display = ("key", "text", "method", "retired_at")
    search_fields = ("key", "search_text")


@admin.register(models.ModelImport)
class ModelImportAdmin(ReadOnlyAdmin):
    list_display = ("at", "actor", "file_sha256")


for model in (
    models.Layer,
    models.Allocation,
    models.Moe,
    models.Tpm,
    models.ConopsStep,
    models.OffNominal,
    models.GlossaryTerm,
    models.BookNote,
    models.Capability,
):
    admin.site.register(model, ReadOnlyAdmin)
