# Uploading content with patches

A patch is a small JSON file in `content/`. It adds or updates world content. It never deletes, and it never touches characters, accounts or discoveries.

## 1. Write the patch
Name it `content/NNNN_short_name.json` (next number up). Never edit one that has been pushed; write a new one.

```json
{
  "wiki.Entry": [
    {"slug": "apothecarium", "title": "The Apothecarium", "kind": "location",
     "teaser": "A shop of jars.",
     "sections": [{"heading": "Shelves", "tier": 2, "body": "Rows of labelled jars."}]}
  ],
  "world.Location": [
    {"slug": "town", "title": "Town", "biome": "Forest"},
    {"slug": "inn", "title": "The Inn", "biome": "Forest", "parent": "town"}
  ]
}
```

- Rows are matched by `slug` (or `name` for biomes and occupations). Same key = overwrite; fields you leave out stay as they are.
- Links use names/slugs, not ids. Put a parent before its children.
- Allowed: `wiki.Entry`, `wiki.Quest`, `world.Biome`, `world.Location`, `bestiary.MonsterType`, `bestiary.MonsterSpawn`, `characters.Occupation`.
- `tier` 2 = Known, 3 = Studied.

## 2. Apply it locally
```
python manage.py import_content content/0001_name.json --dry-run   # preview, changes nothing
python manage.py import_content content/0001_name.json             # apply
python manage.py import_content --pending                          # everything not yet applied
```
Each patch runs once (recorded in PatchLog). A bad patch changes nothing.

## 3. See what players can see
New entries are **hidden**; a patch never reveals anything.
1. Run the site: `python manage.py runserver`.
2. Log in as a player character (not the GM) and open the wiki/Places. Your new entry should be absent and its URL a 404.
3. As GM, grant a discovery in game, then reload as the player. You see only the discovered level (Rumour: teaser; Known/Studied: sections of that tier or lower).
4. `gm_notes` never shows to players.

## 4. Ship it
Commit the patch and push. Deployment applies pending patches.
