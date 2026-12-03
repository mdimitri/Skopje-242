# text/ — all Macedonian text of the game (for the human editor)

Many strings the game shows or speaks are in these files, but some user-facing text is still in the
code (including loading-screen labels). Code can ask for text by key (`TXT("talk.0042")`), and
`src/texts.py` loads **every `*.txt` file in this folder** at start-up.

| File | What is in it |
|------|---------------|
| `01_ui_and_menus.txt` | menus, HUD, loading screen, settings, save slots, notifications, selfie |
| `02_characters_and_vehicles.txt` | playable characters, car names, buses/trams, police/ambulance, radio, voice |
| `03_places_and_pois.txt` | neighbourhoods, types of places (⚠ some matched against map data) |
| `04_shops_and_vendors.txt` | what shops, kiosks and vendors sell, their chatter |
| `05_dialogue_pedestrians.txt` | what pedestrians say, bump reactions, "people with problems" |
| `06_dialogue_slang.txt` | slang word lists and the per-character slang styles (see `docs/Skopje_slang_bible.txt`) |
| `07_dialogue_hero_and_hood.txt` | hero lines, neighbourhood lines, bump comments, loading-screen showcase |
| `08_tools_and_posters.txt` | poster captions, street-junk names, radio list (build tools) |
| `09_pedestrian_encounters.txt` | pedestrian greetings, encounter prompts, replies, and escalating reactions |
| `09_graffiti.txt` | graffiti picked and rasterized by `src/graffiti.py` |
| `10_neighbourhood_tooltips.txt` | extra entrance banners picked by `src/hood_lines.py` |
| `10_poi_tooltips.txt` | guidance picked on approach to a walk-in POI by `src/poi.py` |
| `10_settings_explanations.txt` | alternative descriptions picked once when opening settings by `src/optmenu.py` |
| `10_street_speech.txt`, `10_pursuit_orders.txt` | short shouts and sayings grouped by language setting |

## Where variation is selected

| Surface | Runtime selection |
|---|---|
| Menus, HUD, loading, updater | `menu.py`, `optmenu.py`, `hud.py`, `hudkit.py`, `strings.py`, `ui.py` and `updater.py` use a mix of keyed text and in-code strings. Some values are labels or names, while others are explanations and event messages. |
| Walk-in places, shops and services | `poi.py`, `poi_vendors.py`, `services.py` and `compounds.py` own menu actions and their result text. POIs select guidance by category. Map matching and vendor inference also use names from data. |
| Ambient and reactive pedestrian speech | `talk.py` chooses between personas, districts, time of day, problems, slang and jokes. `peds_lines.py` combines archetype topics with openers. `actors.py`, `bible_lines.py`, `bump_lines.py` and `wanted.py` select reactions by trigger, escalation and language level. |
| F conversations | `convo.py` runs the graph from `convo_lines.py`. `convo_wild.py` supplies approach stories and game effects. `convo_topics.py` supplies shared exchanges and exit wording, and `convo_routes.py` adds longer location-based follow-ups. |
| Heroes | `hero_profiles.py`, `hero_stories.py` and `hero_names.py` give each hero their identity. `main.py` selects H shouts from `hero_lines.py` and the extra language-tiered bank in `street_speech.py`. |
| Signs, posters and graffiti | Captions and names pass through the relevant build or raster tools. The on-disk atlas or baked geometry determines when edits appear. |

## Format

```
# --- function `say` · data `GREET` ---     <- where the text is used (comment, ignore when editing)
# used in: talk.py > say, talk.py > react   <- which code reads it
# [baba · greeting]                          <- who/what it belongs to
talk.0042 = Добар ден!                       <- key = text   (edit only the text)
```

- Lines starting with `#` and empty lines are comments; the game ignores them.
- **Never change the key** (`talk.0042`). Do not delete or reorder entries; edit the text instead.
- Escapes: `\n` new line, `\t` tab, `\\` backslash, `\s` a space at the very start/end of a text.
- Keep placeholders exactly as they are: `{name}`, `{}`, `%s`, `%d` … (the code fills them in).
- `sentence:` comments show how fragments are glued together in the game; `⟨…⟩` is a value inserted by code.
- `WARNING: lookup` means the text is also compared with other data (e.g. map names). Do not reword it
  without the developer.
- Save as UTF-8. Comments are English; texts are Macedonian.

## Check your edits

```
python tools/check_text.py
```
It checks syntax and literal key references. Dynamically constructed keys can be reported as unused;
inspect their callers before removing them. Then run the game
(`run.bat demo` for a quick look).

For conservative language checks on every keyed text, run `python tools/check_text.py --smart-editor`.
For a single candidate or agent workflow, use `python -m smartEditor check --text "..."` or send a JSON
request with `python -m smartEditor request request.json`. SmartEditor applies only narrow mechanical fixes;
grammar, meaning, natural Skopje usage, and speaker fit still need a contextual agent or human review.

## Notes for developers

- New text: add `module.NNNN = text` (next free number of that module) to a suitable file and use `TXT("module.NNNN")` in the code.
- Text baked into the cached world (street junk, shop signs) needs `run.bat refresh`; poster images need `python tools/make_posters.py`.
