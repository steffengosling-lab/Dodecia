# Patch notes

## 2026-12-20
- Added `import_content` command and `PatchLog` (content patches apply once, never delete).
- Added River and Coastal biomes (infection 20 / 10, rest 0, Standard travel, danger 2), with themes, in `seed_data.py` and patch `content/0001_biomes.json`.

- Deploy: added start.sh and railway.toml (migrate, import_content --pending, seed --if-empty, collectstatic, gunicorn); DJANGO_DB_PATH for the volume; `seed --if-empty`; untracked db, staticfiles and pycache; removed psycopg.

## 2026-12-20 (UI)
- Character page: each mastery row has Roll (+1 XP) and Crit (+2 XP) buttons; the bottom Log a roll dropdowns are removed.

- GM: Wiki reveal pages (gm/wiki/): Reveal (Known) and Rumour buttons for an entry and every entry it links to; never lowers a level; party only.

- Players: the Journal tab is replaced by People (/people/): discovered NPCs with a live name filter, teaser and where they were met, plus a short Recently learned list.
