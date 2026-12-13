import random
from dataclasses import dataclass

from rules.services import infection_chance

from .models import MonsterSpawn, MonsterType


@dataclass
class Encounter:
    monster: MonsterType
    count: int
    infection_by_zone: dict


def infection_by_zone(monster, biome):
    """Chance (%) that a wound from this monster, taken in this biome, becomes infected, per zone."""
    return {
        zone: infection_chance(biome.infection_rating, zone, monster.damage_type.name, flags=monster.wound_flags)
        for zone in ("head", "body", "legs")
    }


def roll_encounter(biome, max_danger=None, rng=None):
    """Weighted pick from the biome's spawn table. Returns None if nothing can spawn."""
    rng = rng or random.Random()
    spawns = MonsterSpawn.objects.filter(biome=biome).select_related("monster__attack_tier", "monster__damage_type")
    if max_danger:
        spawns = spawns.filter(monster__danger_rating__lte=max_danger)
    spawns = list(spawns)
    if not spawns:
        return None
    spawn = rng.choices(spawns, weights=[s.weight for s in spawns], k=1)[0]
    count = rng.randint(spawn.group_min, max(spawn.group_min, spawn.group_max))
    return Encounter(monster=spawn.monster, count=count, infection_by_zone=infection_by_zone(spawn.monster, biome))
