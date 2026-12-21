# Patch notes

## 2026-12-20
- Added `import_content` command and `PatchLog` (content patches apply once, never delete).
- Added River and Coastal biomes (infection 20 / 10, rest 0, Standard travel, danger 2), with themes, in `seed_data.py` and patch `content/0001_biomes.json`.

- Deploy: added start.sh and railway.toml (migrate, import_content --pending, seed --if-empty, collectstatic, gunicorn); DJANGO_DB_PATH for the volume; `seed --if-empty`; untracked db, staticfiles and pycache; removed psycopg.

## 2026-12-20 (UI)
- Character page: each mastery row has Roll (+1 XP) and Crit (+2 XP) buttons; the bottom Log a roll dropdowns are removed.

- GM: Wiki reveal pages (gm/wiki/): Reveal (Known) and Rumour buttons for an entry and every entry it links to; never lowers a level; party only.

- Players: the Journal tab is replaced by People (/people/): discovered NPCs with a live name filter, teaser and where they were met, plus a short Recently learned list.

- Gear: new Item model (armour by zone, weapons with mastery, damage type, damage modifier and refinement, equip status; migration 0003). Character page shows Guard per zone (base 2/4/4 + best equipped armour) and the equipped weapon with Attack and Crit buttons. Players equip/unequip their own items; the GM adds items in the admin.

- Combat rules clarified (CLAUDE.md, character page hint, worked-example test): Guard is added to the player's defence roll; a player's attack total minus the monster's Guard is the damage.

- Armour bonus: the best equipped piece in a zone raises that zone's Guard and also reduces damage taken there (armour_bonus_for helper); character page and CLAUDE.md say so.

- Quests: new Quest (a wiki entry with type, aim, provider, reward, status) and QuestNote models (wiki 0002). Players get a Quests tab with a board grouped Active/Available/Finished and a quest page with private notes; Rumour shows title and teaser only, and an undiscovered provider shows as Unknown. Quests can be added by patch (wiki.Quest) or in the admin; the GM reveals them like any entry.

- Deploy: start command (`bash start.sh`) is now set on the Railway service itself; removed railway.toml (Config as Code is deprecated from 2027-01-01). If the service is ever rebuilt, set the start command again.

- CLAUDE.md: patches go straight to main, everything else on a branch; status line updated.

- Content patch 0002: a "Wilderness" location for every biome (14), hidden until revealed.
- Player sheet: two-column layout (masteries left; Guard and an Actions / Inventory tabbed panel right). Inventory groups Equipped and Carried, and Equip/Unequip returns to the Inventory tab. Pages can now be wide (`page_class` block in base.html).
- GM Table (`/gm/table/`, staff only): four columns. Party, location, biome, environment infection and rest figures, encounter roller (existing spawn tables), current scene and latest quests; player cards with HP, Guard, weapon, conditions, "give condition" and "give item"; wiki list and entry panels with Reveal / Rumour. No model changes, no migrations.
- GM condition, HP and status buttons can return to the page they were pressed on (GM pages only).

- Connection graph: new `LocationLink` model (migration world.0003) joining two locations, two-way, with an optional label and distance override (otherwise miles come from the map coordinates). Interactive SVG graph (drag, hover highlight, click for details) at `/map/` for players and `/gm/map/` for the GM, who also gets Move party / Reveal buttons. Players see a place at Known or above and a route only when they know both ends; undiscovered places are not in the page data. Links can be added by patch (`world.LocationLink`, matched on the pair a/b) and in the admin.
