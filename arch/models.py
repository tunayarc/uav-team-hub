"""The system model in four Arcadia layers (SPEC §4), imported from data/model.json.

Every imported table has a natural `key` (the id in the file) and `retired_at`:
`import_model` updates rows by key and retires the rows the file no longer has,
it never deletes them (D51). Only the ownership fields (SPEC §4.1) are edited in
the app; everything else comes from the file.
"""

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Length, Trim
from django.db.models.lookups import GreaterThan

from accounts.models import subteam_choices

LAYER_KEYS = ("oa", "sa", "la", "pa")
OWNED_LAYERS = frozenset({"la", "pa"})  # nodes that can have an owner (SPEC §4.1)
INTERFACE_LAYER = "pa"  # edges that can have an owner: the ICD's interfaces


def not_blank(field: str, name: str) -> models.CheckConstraint:
    return models.CheckConstraint(condition=GreaterThan(Length(Trim(field)), 0), name=name)


def owner_needs_subteam(name: str) -> models.CheckConstraint:
    return models.CheckConstraint(
        condition=Q(owner_person__isnull=True) | ~Q(owner_subteam=""),
        name=name,
        violation_error_message="Choose the owner subteam.",
    )


class LiveQuerySet(models.QuerySet):
    def live(self):
        return self.filter(retired_at__isnull=True)


class Imported(models.Model):
    key = models.CharField(max_length=40, unique=True, help_text="The id in data/model.json.")
    order = models.PositiveSmallIntegerField(default=0)
    retired_at = models.DateTimeField(
        null=True, blank=True, help_text="Set when the model file no longer has this row."
    )

    objects = LiveQuerySet.as_manager()

    class Meta:
        abstract = True
        ordering = ["order", "pk"]

    def __str__(self):
        return self.key


class Layer(Imported):
    code = models.CharField(max_length=4)
    name = models.CharField(max_length=80)
    question = models.CharField(max_length=200, blank=True)
    canvas_height = models.PositiveSmallIntegerField()
    guide_question = models.TextField(blank=True)
    guide_books = models.TextField(blank=True)
    guide_outputs = models.TextField(blank=True)
    guide_reading = models.TextField(blank=True)

    class Meta(Imported.Meta):
        constraints = [
            not_blank("key", "arch_layer_key_not_blank"),
            models.CheckConstraint(
                condition=Q(canvas_height__gt=0), name="arch_layer_canvas_positive"
            ),
        ]

    def __str__(self):
        return self.code

    @property
    def short_name(self) -> str:
        """ "Operational" for "Operational Analysis": the tab label; the tag gives the code."""
        return self.name.split()[0]


class Kind(models.TextChoices):
    ENTITY = "ent", "Operational entity"
    ACTIVITY = "act", "Operational activity"
    SYSTEM = "sys", "System"
    FUNCTION = "fn", "System function"
    ACTOR = "actor", "Actor"
    GROUP = "grp", "Component group"
    COMPONENT = "lc", "Logical component"
    PHYSICAL = "pn", "Physical node"


CONTAINER_KINDS = frozenset({Kind.ENTITY, Kind.SYSTEM, Kind.GROUP})


class NodeState(models.TextChoices):
    NONE = "", "–"
    CUSTOM = "custom", "Own work"
    TBD = "tbd", "To be chosen"
    OPTIONAL = "opt", "Optional"


class Method(models.TextChoices):
    TEST = "T", "Test"
    ANALYSIS = "A", "Analysis"
    INSPECTION = "I", "Inspection"
    DEMONSTRATION = "D", "Demonstration"


class Requirement(Imported):
    text = models.TextField()
    rationale = models.TextField(blank=True)
    method = models.CharField(max_length=1, choices=Method.choices)
    source = models.CharField(max_length=120, blank=True)
    functions = models.ManyToManyField(
        "Node", related_name="traced_requirements", blank=True, help_text="From req[5]."
    )
    search_text = models.TextField(blank=True, editable=False)

    class Meta(Imported.Meta):
        constraints = [
            not_blank("key", "arch_requirement_key_not_blank"),
            models.CheckConstraint(
                condition=Q(method__in=Method.values), name="arch_requirement_method_valid"
            ),
        ]


class Node(Imported):
    layer = models.ForeignKey(Layer, on_delete=models.PROTECT, related_name="nodes")
    label = models.CharField(max_length=200)
    kind = models.CharField(max_length=8, choices=Kind.choices)
    description = models.TextField(blank=True)
    x = models.PositiveSmallIntegerField()
    y = models.PositiveSmallIntegerField()
    w = models.PositiveSmallIntegerField()
    h = models.PositiveSmallIntegerField()
    state = models.CharField(max_length=8, choices=NodeState.choices, blank=True)
    requirements = models.ManyToManyField(
        Requirement, related_name="listing_nodes", blank=True, help_text="The node's `r` list."
    )
    owner_subteam = models.CharField(max_length=32, choices=subteam_choices, blank=True)
    owner_person = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    search_text = models.TextField(blank=True, editable=False)

    class Meta(Imported.Meta):
        indexes = [models.Index(fields=["layer", "order"], name="arch_node_layer_order")]
        constraints = [
            not_blank("key", "arch_node_key_not_blank"),
            not_blank("label", "arch_node_label_not_blank"),
            models.CheckConstraint(condition=Q(kind__in=Kind.values), name="arch_node_kind_valid"),
            models.CheckConstraint(
                condition=Q(state__in=NodeState.values), name="arch_node_state_valid"
            ),
            models.CheckConstraint(condition=Q(w__gt=0) & Q(h__gt=0), name="arch_node_size"),
            owner_needs_subteam("arch_node_owner_needs_subteam"),
        ]

    def __str__(self):
        return self.label

    @property
    def is_container(self) -> bool:
        return self.kind in CONTAINER_KINDS

    @property
    def can_have_owner(self) -> bool:
        return self.layer.key in OWNED_LAYERS and self.retired_at is None

    @property
    def owner_short(self) -> str:
        names = getattr(settings, "TEAM_SUBTEAM_SHORT_NAMES", {})
        return names.get(self.owner_subteam, self.get_owner_subteam_display())


class Allocation(models.Model):
    """`to` in the file: this node is realised by a node of the layer below."""

    source = models.ForeignKey(Node, on_delete=models.PROTECT, related_name="allocations")
    target = models.ForeignKey(Node, on_delete=models.PROTECT, related_name="realises")
    order = models.PositiveSmallIntegerField(default=0)
    retired_at = models.DateTimeField(null=True, blank=True)

    objects = LiveQuerySet.as_manager()

    class Meta:
        ordering = ["source", "order", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["source", "target"], name="arch_allocation_unique"),
            models.CheckConstraint(
                condition=~Q(source=F("target")), name="arch_allocation_not_self"
            ),
        ]

    def __str__(self):
        return f"{self.source_id} → {self.target_id}"


class Edge(models.Model):
    """A flow between two nodes of one layer; on PA, an interface (ICD row)."""

    layer = models.ForeignKey(Layer, on_delete=models.PROTECT, related_name="edges")
    source = models.ForeignKey(Node, on_delete=models.PROTECT, related_name="+")
    target = models.ForeignKey(Node, on_delete=models.PROTECT, related_name="+")
    label = models.CharField(max_length=200)
    negative = models.BooleanField(
        default=False, help_text="An emergency flow or an input to reject."
    )
    order = models.PositiveSmallIntegerField(default=0)
    owner_subteam = models.CharField(max_length=32, choices=subteam_choices, blank=True)
    owner_person = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    retired_at = models.DateTimeField(null=True, blank=True)

    objects = LiveQuerySet.as_manager()

    class Meta:
        ordering = ["layer__order", "order", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["layer", "source", "target"], name="arch_edge_unique_pair"
            ),
            models.CheckConstraint(condition=~Q(source=F("target")), name="arch_edge_not_self"),
            owner_needs_subteam("arch_edge_owner_needs_subteam"),
        ]

    def __str__(self):
        return f"{self.source} → {self.target}: {self.label}"

    @property
    def can_have_owner(self) -> bool:
        return self.layer.key == INTERFACE_LAYER and self.retired_at is None


class Moe(Imported):
    """A measure of effectiveness: how the task points are split (OA extras)."""

    name = models.CharField(max_length=120)
    weight = models.PositiveSmallIntegerField()

    class Meta(Imported.Meta):
        verbose_name = "measure of effectiveness"
        constraints = [not_blank("key", "arch_moe_key_not_blank")]


class Tpm(Imported):
    """A technical performance measure (SA extras)."""

    measure = models.CharField(max_length=120)
    unit = models.CharField(max_length=40, blank=True)
    limit = models.CharField(max_length=120, blank=True)
    requirement = models.ForeignKey(
        Requirement, null=True, blank=True, on_delete=models.PROTECT, related_name="tpms"
    )

    class Meta(Imported.Meta):
        verbose_name = "technical performance measure"
        constraints = [not_blank("key", "arch_tpm_key_not_blank")]


class ConopsStep(Imported):
    """A step of the mission (ConOps). Keyed by its position in the file."""

    title = models.CharField(max_length=120)
    text = models.TextField()

    class Meta(Imported.Meta):
        verbose_name = "ConOps step"
        constraints = [not_blank("key", "arch_conops_key_not_blank")]


class OffNominal(Imported):
    """An off-nominal scenario. Keyed by its position in the file."""

    title = models.CharField(max_length=120)
    text = models.TextField()

    class Meta(Imported.Meta):
        verbose_name = "off-nominal scenario"
        constraints = [not_blank("key", "arch_offnominal_key_not_blank")]


class GlossaryTerm(Imported):
    term = models.CharField(max_length=120)
    definition = models.TextField()
    search_text = models.TextField(blank=True, editable=False)

    class Meta(Imported.Meta):
        constraints = [not_blank("key", "arch_glossary_key_not_blank")]


class BookNote(Imported):
    """A correction made from the NASA handbook and Kossiakoff ("Checked against the
    books"). Keyed by its position in the file."""

    text = models.TextField()

    class Meta(Imported.Meta):
        constraints = [not_blank("key", "arch_booknote_key_not_blank")]


class Capability(Imported):
    """What the aircraft must be able to do; test results per capability arrive with
    the project log (Milestone 4). `nodes` are the SA functions and LA components the
    capability exercises (D54, docs/plans/capability-map.md); never OA or PA."""

    label = models.CharField(max_length=120)
    nodes = models.ManyToManyField(Node, related_name="capabilities", blank=True)

    class Meta(Imported.Meta):
        verbose_name_plural = "capabilities"
        constraints = [not_blank("key", "arch_capability_key_not_blank")]

    def __str__(self):
        return self.label


class ModelImport(models.Model):
    """One run of `import_model` that changed something: the target of its audit event."""

    at = models.DateTimeField()
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    file_sha256 = models.CharField(max_length=64)
    summary = models.JSONField(default=dict)

    class Meta:
        ordering = ["-at", "-pk"]

    def __str__(self):
        return f"Model import {self.at:%Y-%m-%d %H:%M}"
