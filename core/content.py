"""Content patches: JSON files that create or update world content.

Rules: a patch overwrites rows that share its natural key and never deletes;
fields it leaves out are untouched; only the models listed in SPECS can be
patched (never characters, accounts, discoveries or scene history), so a patch
cannot make anything visible to players."""
import json

from django.core.exceptions import ValidationError
from django.db import transaction

from bestiary.models import MonsterSpawn, MonsterType
from characters.models import Occupation, OccupationMastery
from rules.models import DamageType, Mastery, Tier
from wiki.models import Entry, EntrySection, Quest
from world.models import Biome, Location, LocationLink


class PatchError(Exception):
    pass


# model label -> (model, natural key field, {fk field: (related model, its key field)}, child spec)
SPECS = {
    "world.Biome": (Biome, "name", {}, None),
    "wiki.Entry": (Entry, "slug", {}, ("sections", EntrySection, "entry", ("heading",), {})),
    "wiki.Quest": (Quest, "slug", {"provider": (Entry, "slug")}, ("sections", EntrySection, "entry", ("heading",), {})),
    "world.Location": (Location, "slug", {"biome": (Biome, "name"), "parent": (Location, "slug")}, None),
    "world.LocationLink": (LocationLink, None, {"a": (Location, "slug"), "b": (Location, "slug")}, None),
    "bestiary.MonsterType": (
        MonsterType, "slug", {"attack_tier": (Tier, "name"), "damage_type": (DamageType, "name")}, None,
    ),
    "bestiary.MonsterSpawn": (
        MonsterSpawn, None, {"biome": (Biome, "name"), "monster": (MonsterType, "slug")}, None,
    ),
    "characters.Occupation": (
        Occupation, "name", {},
        ("masteries", OccupationMastery, "occupation", ("mastery",),
         {"mastery": (Mastery, "name"), "tier": (Tier, "name")}),
    ),
}
NEVER_SET = {"id", "pk", "created_at", "entry_ptr"}
# Spawns have no single key: they are matched on (biome, monster).
SPAWN_KEY = ("biome", "monster")


def _fields(model):
    return {f.name for f in model._meta.concrete_fields} - NEVER_SET


def _resolve(value, related, key_field, where):
    try:
        return related.objects.get(**{key_field: value})
    except related.DoesNotExist:
        raise PatchError(f"{where}: no {related.__name__} with {key_field} {value!r}")


def _upsert(model, lookup, values, where):
    unknown = set(values) - _fields(model)
    if unknown:
        raise PatchError(f"{where}: unknown field(s) {sorted(unknown)}")
    obj = model.objects.filter(**lookup).first()
    if obj is None:
        obj = model(**lookup)
        if model is Location and "kind" not in values:
            obj.kind = Entry.LOCATION
    for name, val in values.items():
        setattr(obj, name, val)
    try:
        obj.full_clean()
    except ValidationError as exc:
        raise PatchError(f"{where}: {exc.message_dict if hasattr(exc, 'error_dict') else exc.messages}")
    obj.save()
    return obj


def _apply_record(label, record, summary):
    model, key, fks, child = SPECS[label]
    record = dict(record)
    children = record.pop(child[0], []) if child else []
    for fk, (related, rkey) in fks.items():
        if record.get(fk) is not None:
            record[fk] = _resolve(record[fk], related, rkey, f"{label} {fk}")
    if label == "bestiary.MonsterSpawn":
        missing = [k for k in SPAWN_KEY if k not in record]
        if missing:
            raise PatchError(f"{label}: needs {missing}")
        lookup = {k: record.pop(k) for k in SPAWN_KEY}
        where = f"{label} {lookup['biome']}/{lookup['monster']}"
    elif label == "world.LocationLink":
        missing = [k for k in ("a", "b") if k not in record]
        if missing:
            raise PatchError(f"{label}: needs {missing}")
        a, b = record.pop("a"), record.pop("b")
        a, b = (a, b) if a.pk <= b.pk else (b, a)  # links are stored lower id first
        lookup = {"a": a, "b": b}
        where = f"{label} {a.slug} - {b.slug}"
    else:
        if key not in record:
            raise PatchError(f"{label}: every record needs a {key!r}")
        lookup = {key: record.pop(key)}
        where = f"{label} {lookup[key]!r}"
    existed = model.objects.filter(**lookup).exists()
    obj = _upsert(model, lookup, record, where)
    summary.append(f"{'updated' if existed else 'created'} {where}")
    if child:
        _, cmodel, parent_field, ckeys, cfks = child
        for item in children:
            item = dict(item)
            for fk, (related, rkey) in cfks.items():
                if item.get(fk) is not None:
                    item[fk] = _resolve(item[fk], related, rkey, f"{where} {fk}")
            missing = [k for k in ckeys if k not in item]
            if missing:
                raise PatchError(f"{where}: child needs {missing}")
            clookup = {parent_field: obj, **{k: item.pop(k) for k in ckeys}}
            cexisted = cmodel.objects.filter(**clookup).exists()
            _upsert(cmodel, clookup, item, f"{where} child")
            summary.append(f"  {'updated' if cexisted else 'created'} {cmodel.__name__} {list(clookup.values())[1:]}")


def apply_patch_data(data):
    """Apply one patch's parsed JSON. Returns a list of summary lines. Call inside a transaction."""
    if not isinstance(data, dict):
        raise PatchError("A patch must be a JSON object of {model label: [records]}.")
    unknown = set(data) - set(SPECS)
    if unknown:
        raise PatchError(f"Models that cannot be patched: {sorted(unknown)}. Allowed: {sorted(SPECS)}")
    summary = []
    for label in SPECS:  # dependency order, whatever order the file uses
        for record in data.get(label, []):
            _apply_record(label, record, summary)
    return summary


def load_patch(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PatchError(f"{path.name}: cannot read patch ({exc})")


@transaction.atomic
def run_patches(paths, dry_run=False):
    """Apply patches not yet in PatchLog, in name order, in one transaction."""
    from core.models import PatchLog

    report = []
    for path in sorted(paths, key=lambda p: p.name):
        if PatchLog.objects.filter(name=path.name).exists():
            report.append((path.name, ["already applied, skipped"]))
            continue
        try:
            lines = apply_patch_data(load_patch(path))
        except PatchError as exc:
            raise PatchError(f"{path.name}: {exc}")
        PatchLog.objects.create(name=path.name)
        report.append((path.name, lines))
    if dry_run:
        transaction.set_rollback(True)
    return report
