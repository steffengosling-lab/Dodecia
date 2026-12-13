# Mastery: TTRPG companion

A Django project for the d12 + Mastery system (SRD v1.2). Players log in as a character, read a wiki that only shows what they have discovered, and log their own XP. The GM runs the party, rests, biomes and discoveries.

## Run it locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed          # masteries, tiers, statuses, biomes, 12 occupation suggestions
python manage.py seed_demo     # optional: dev-only GM, player and placeholder wiki entries
python manage.py runserver
```

Demo logins (development only): `gm` / `gm-dev-only`, `player` / `player-dev-only`. You can also log in as `Demo Wanderer` (a character name).

Create your own GM: `python manage.py createsuperuser` (superusers are staff and see the GM tab).

Run the tests: `python manage.py test`

## What is built

| Area | Status |
|---|---|
| Custom CSS default (`static/css/custom.css`, loaded in `templates/base.html`) | Done |
| Login by username or character name | Done |
| Registration with character creation, job suggestions, live 25-point buy (server validated, Master blocked) | Done |
| Multiple characters per account, one active, switcher in the header | Done |
| My Character tab on every page, character sheet, HP, statuses, mastery tiers with XP bars | Done |
| Players log their own XP (1 per roll, 2 on natural 12 or 1), pending until Rest, GM can void | Done |
| XP consolidation and tier promotion at Rest (10 / 30 / 100 / 200 / 400) | Done |
| Wiki with discovery levels (Rumour, Known, Studied), party-wide knowledge plus bespoke per-character knowledge | Done |
| Undiscovered entries: 404, absent from lists and search, links redacted | Done |
| Journal of discoveries | Done |
| GM dashboard: party HP and statuses, rest (consolidate XP, advance day, expire statuses), pending XP, discovery grants, biome overview | Done |
| Rules functions with SRD worked examples (infection, recovery, combat, point buy) | Done, tested |
| NPC generator: weighted job, seniority (Apprentice to Veteran, capped at Expert), speciality, quirk, disposition, name tables. Drafts are edited, then approved into a hidden wiki entry | Done |
| Monsters: Attack Value (base + tier bonus), HP, guard per zone, damage type, wound flag, weakness. Biome spawn tables and an encounter roller showing infection risk per zone. Stats unlock at wiki Studied level | Done |
| Biome themes: per-biome CSS files change the palette and background (forest, swamp, mountain, desert, jungle, city, village, road, ruins, dungeon, sewer, corrupted land). Players see the biome their character is in, and an open scene overrides it. GM theme preview and a move-the-party control | Done |
| Scenes and wounds: record a wound (zone, damage type, flags), HP floors at 0, Last Breath starts, First Aid DC 12 stabilises, survivors gain Major Trauma. Scene close rolls the d100 infection check for each wound, ticks bleeding and poison, clears Winded, and resolves Last Breath (death, or Mercy). Immediate Death only in Lethal Stakes scenes | Done |
| Rest: Recovery Score (shelter + biome + meal + care + hearty portion - penalties) sets HP regained, hunger (Hungry, Starving), Tired and Exposed, infection rechecks and progression (Minor to Major to Sepsis to death, or stepped down by treatment), Stabilised to Recovering to Healthy, XP banked, day advances | Done |
| Quest boards | Next (Phase 6) |
| Alchemy | Later (Phase 7) |

Wiki content is authored in the Django admin at `/admin/` (entries with sections, locations with biome and map coordinates), then granted to players at `/gm/discoveries/`.

## Wiki URLs

Entry pages are `/wiki/<slug>/` rather than `/wiki/<kind>/<slug>/`, because slugs are unique across all entry types.

## Deploying to a VPS behind Cloudflare

1. Copy `.env.example`, fill it in, and export it for the service. Set `DJANGO_DEBUG=0`, a real `DJANGO_SECRET_KEY`, your hostnames, and `DJANGO_BEHIND_PROXY=1`.
2. Create a PostgreSQL database and set the `POSTGRES_*` variables.
3. `pip install -r requirements.txt`, then `python manage.py migrate`, `python manage.py seed`, `python manage.py collectstatic --noinput`.
4. Run with `gunicorn mastery.wsgi` behind nginx or Caddy. WhiteNoise serves static files.
5. In Cloudflare, proxy the DNS record to the VPS and set SSL/TLS to Full (strict) with an origin certificate. Optionally use a Cloudflare Tunnel so the VPS needs no open ports.
6. Never run `seed_demo` in production (it refuses when `DJANGO_DEBUG=0`).

## NPC and monster generators

- **NPCs** (`/gm/npcs/`): pick a job (or random, weighted by how common it is), a count, a location and a name style. Each NPC rolls a seniority that shifts the job's template tiers (Apprentice -2, Journeyman -1, Seasoned 0, Veteran +1), always between Beginner and Expert. They get a speciality drawn from their best mastery, a quirk and a disposition. NPCs never roll in play. Passive DCs come from the tier table, and anything not trained defaults to DC 6. Approving a draft creates a wiki entry that stays hidden until you grant a discovery.
- **Names, quirks, specialities and seniority weights** live in `npcs/generator_data.py`. Add name cultures in the admin under Name tables.
- **Monsters** (`/gm/monsters/`): six starter creatures and spawn tables are seeded once and never overwritten, so edit or replace them in the admin. The player rolls a defence against the Attack Value. **Roll an encounter** picks from a biome's weighted spawn table and shows the infection chance per wound zone for that biome.

## Scenes, wounds and rest (Phase 4)

Open **GM > Scenes > New scene**. Pick participants and a location or biome (this sets the infection rating and rest modifier). Record wounds as they happen. Treat them (Bandage, First Aid, Poultice) before the scene closes to lower their infection chance. **Close scene** runs the whole pipeline and writes a report.

- A scene of type **Rest** also runs recovery using its shelter, meal quality, cook and hearty-portion settings.
- **Quick rest** on the GM dashboard is a Poor shelter and a Poor meal for everyone, for when you just need the day to pass.
- Untreated Last Breath dies at scene end unless you tick **Mercy** at close.
- Infection chance is capped at 95%. Every d100 roll is stored, so you can see what was rolled against what.

## Biome themes

`static/css/custom.css` is always loaded and holds all layout and components. When a character is in a biome, `base.html` also loads `static/css/themes/<biome>.css` after it. A theme only sets CSS variables: the palette and `--atmosphere`, a stack of background layers painted on a fixed layer behind the page. Nothing else changes, so every page works with or without a theme.

- **Which biome applies:** an open scene the character is in wins (its biome, or its location's biome). Otherwise the character's current location. With neither, the default look is used. Opening a scene at a location also moves its participants there. **GM > Where is the party?** moves everyone.
- **Players see the biome name** in the header, never a location name, so it cannot spoil an undiscovered place.
- **GM preview:** **GM > Themes** pins any theme on your own screen. Players are not affected.
- **Adding or tuning a theme:** copy a file in `static/css/themes/`, rename it, and change the `data-biome` name inside. If the file name differs from the biome name, set the biome's **Theme** field in the admin. `tools/make_themes.py` regenerates the twelve bundled themes (it writes the SVG silhouettes), but you can also just edit the CSS by hand.
- **Readability:** a reading scrim sits behind the page content. `tools/measure_theme_contrast.py` renders every theme in a real browser at three screen sizes, finds the worst-case background behind the text, and checks WCAG AA (4.5:1). With `--write` it records that colour in each theme's header, and the unit test checks each palette against it. Re-run it after changing an atmosphere.
