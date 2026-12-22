# HYKX Unified Exercise Dataset — Restructuring & Implementation Plan

Date: 2026-12-22 · Target file: `resources/unified/exercises.unified.json` (one file, one dataset)

## 1. Decision

**One dataset: the unified catalog, built on the OLD file's JSON format (so existing code keeps working), with NEW content and media taking priority wherever an exercise exists in both.**

Why this and not NEW or OLD alone:
- NEW alone: 200 exercises, only 14 Core / 45 Lower; confirms only 17 of the 34 unique bespoke-plan exercises. Cannot power Browse Workouts tabs or plans.
- OLD alone: 180px GIFs, inconsistent muscle fields, no difficulty.
- The backend already reads the OLD format (`workout/management/commands/seed_client_catalog.py` reads `name, body_part/category, target, secondary_muscles, equipment, image, gif_url, instruction_steps.en, instructions.en`). Keeping those keys means the seeder works unchanged on day one; new fields are additive.

Priority rule per exercise: **NEW (vital) > OLD (gymvisual)** for name, text, difficulty, media. OLD supplies translations (only if English text unchanged) and everything NEW lacks. Spreadsheets supply `hykx_section`, `movement_type`, `joint_type`, `modality`, `level` where the name matches, and plan membership.

## 2. JSON format

The examples below are **illustrative** (names, ids and paths are placeholders, not real records). Top level: a JSON array of exercise objects (same as the old file). Keys marked **(kept)** are identical to the OLD format; **(new)** are additions.

| Key | Type | Allowed values / notes |
|---|---|---|
| `id` **(kept, redefined)** | string | Internal, stable: `"HX0001"`. Never reuse source ids. |
| `source` (new) | string | `"vital"` or `"gymvisual"` — where name/text/media came from |
| `source_id` (new) | string | Original id (`"0007"`) |
| `alt_source` (new) | object\|null | `{ "source": "gymvisual", "source_id": "1021" }` when both exist |
| `name` **(kept)** | string | Lower case, unique, no "(male)/(female)" |
| `category` **(kept)** | string | Body part (same as `body_part`, backward compat) |
| `body_part` **(kept)** | string | upper arms, upper legs, back, waist, chest, shoulders, lower legs, lower arms, cardio, neck |
| `hykx_section` (new) | string | `"upper"` \| `"lower"` \| `"core"` \| `"cardio"` — drives the 3 client tabs |
| `exercise_type` (new) | string | `"strength"` \| `"stretching"` \| `"mobility"` \| `"cardio"` |
| `equipment` **(kept)** | string | One canonical value (body weight, dumbbell, barbell, cable, machine, kettlebell, band, ...) |
| `modality` (new) | string\|null | `"free_weight"` \| `"cable"` \| `"machine"` \| `"bodyweight"` |
| `target` **(kept)** | string | Primary muscle, canonical vocabulary |
| `muscle_group` **(kept, fixed)** | string | Broad group derived from `target` (never contradicts it) |
| `secondary_muscles` **(kept)** | string[] | Canonical vocabulary |
| `difficulty` (new) | string | `"beginner"` \| `"intermediate"` \| `"advanced"` |
| `movement_type` (new) | string\|null | `"push"` \| `"pull"` \| `"static"` |
| `joint_type` (new) | string\|null | `"multi"` \| `"single"` |
| `description` (new) | object | `{ "en": "..." }` plus other languages when available |
| `instructions` **(kept)** | object | `{ "en": "Step 1 ... Step 2 ..." }` joined text |
| `instruction_steps` **(kept)** | object | `{ "en": ["...", "..."] }` — array per language |
| `i18n_status` (new) | object | `{ "en": "original", "it": "stale", "fr": "missing" }` — `stale` = translation of the OLD wording |
| `media` (new) | object | See below |
| `image` **(kept)** | string\|null | Thumbnail path (legacy) |
| `gif_url` **(kept, legacy)** | string\|null | Legacy GIF path; keep until seeder is updated, then drop |
| `media_id` **(kept)** | string\|null | OLD media suffix |
| `plans` (new) | array | `[{ "plan": "gym"\|"home", "day": "push"\|"pull"\|"legs", "position": 1 }]` — empty if not in a plan |
| `is_free` (new) | boolean | `true` if the exercise is in a New-to-Fitness plan |
| `review_flags` (new) | string[] | e.g. `"matched_by_fuzzy"`, `"no_hd_media"`, `"missing_4k"` |
| `attribution` **(kept)** | string | "© Gym visual — https://gymvisual.com/" or vital credit; required per source |
| `created_at` **(kept)** | string | ISO 8601 |

`media` object:

```json
"media": {
  "primary": "video",
  "video": { "480": "media/video/480/HX0001.mp4", "1080": "media/video/1080/HX0001.mp4", "4k": null },
  "gif": "media/gif/HX0001.gif",
  "thumbnail": "media/thumb/HX0001.jpg",
  "source": "vital"
}
```
`primary` is `"video"` when any mp4 exists, else `"gif"`. Paths are relative; the API prefixes the CDN base URL.

### 2.1 Example — exercise in both datasets and in a plan (NEW content wins)

```json
{
  "id": "HX0042",
  "source": "vital",
  "source_id": "0021",
  "alt_source": { "source": "gymvisual", "source_id": "0294" },
  "name": "dumbbell biceps curl",
  "category": "upper arms",
  "body_part": "upper arms",
  "hykx_section": "upper",
  "exercise_type": "strength",
  "equipment": "dumbbell",
  "modality": "free_weight",
  "target": "biceps",
  "muscle_group": "biceps",
  "secondary_muscles": ["forearms"],
  "difficulty": "beginner",
  "movement_type": "pull",
  "joint_type": "single",
  "description": { "en": "..." },
  "instructions": { "en": "Stand tall ... Curl ..." },
  "instruction_steps": { "en": ["Stand tall ...", "Curl ...", "..."] },
  "i18n_status": { "en": "original", "it": "stale", "tr": "stale", "es": "stale", "ru": "stale", "zh": "stale", "hi": "stale", "pl": "stale", "ko": "stale", "fr": "stale" },
  "media": {
    "primary": "video",
    "video": { "480": "media/video/480/HX0042.mp4", "1080": "media/video/1080/HX0042.mp4", "4k": "media/video/4k/HX0042.mp4" },
    "gif": null,
    "thumbnail": "media/thumb/HX0042.jpg",
    "source": "vital"
  },
  "image": "media/thumb/HX0042.jpg",
  "gif_url": null,
  "media_id": null,
  "plans": [ { "plan": "gym", "day": "pull", "position": 8 }, { "plan": "home", "day": "pull", "position": 6 } ],
  "is_free": true,
  "review_flags": [],
  "attribution": "© Vital Animations",
  "created_at": "2026-12-22T00:00:00+00:00"
}
```

### 2.2 Example — OLD-only exercise (GIF fallback)

```json
{
  "id": "HX0310",
  "source": "gymvisual",
  "source_id": "0003",
  "alt_source": null,
  "name": "band standing row",
  "category": "back",
  "body_part": "back",
  "hykx_section": "upper",
  "exercise_type": "strength",
  "equipment": "band",
  "modality": null,
  "target": "upper back",
  "muscle_group": "back",
  "secondary_muscles": ["biceps"],
  "difficulty": null,
  "movement_type": null,
  "joint_type": null,
  "description": { "en": "" },
  "instructions": { "en": "..." },
  "instruction_steps": { "en": ["..."], "it": ["..."] },
  "i18n_status": { "en": "original", "it": "original" },
  "media": { "primary": "gif", "video": { "480": null, "1080": null, "4k": null }, "gif": "media/gif/HX0310.gif", "thumbnail": "media/thumb/HX0310.jpg", "source": "gymvisual" },
  "image": "media/thumb/HX0310.jpg",
  "gif_url": "media/gif/HX0310.gif",
  "media_id": "2gPfomN",
  "plans": [],
  "is_free": false,
  "review_flags": ["no_hd_media", "difficulty_inferred"],
  "attribution": "© Gym visual — https://gymvisual.com/",
  "created_at": "2026-03-18T12:31:32+00:00"
}
```
(`difficulty` for OLD-only items is filled by rule — body weight/band = beginner, otherwise intermediate — and flagged `difficulty_inferred`.)

## 3. Canonical vocabularies (decide once)

- `target` / `secondary_muscles`: use NEW's vocabulary (abs, pectorals, delts, triceps, biceps, glutes, quads, hamstrings, calves, lats, upper back, traps, forearms, adductors, abductors, serratus anterior, spine, cardiovascular system). Map OLD `quadriceps → quads`, `shoulders → delts`, `trapezius → traps`.
- `equipment`: canonical list = OLD's 25 values with merges (`leverage machine`, `sled machine` stay distinct; `resistance band` → `band`; `ez barbell`, `olympic barbell` kept). Strip NEW's bracketed free text.
- `hykx_section`: spreadsheet U/L/C if the exercise is listed; else `waist → core`; `upper legs`, `lower legs → lower`; `cardio → cardio`; all else `upper`. Glutes are `lower` (client requirement 8).

## 4. Restructuring steps (build script)

New script `workout/management/commands/build_unified_dataset.py` (or a standalone script under `scripts/`). Inputs: the four source files. Outputs: `resources/unified/exercises.unified.json`, `resources/unified/match_review.csv`, `resources/unified/plan_gaps.csv`.

1. Load OLD (1,324) → assign `HX####`, set `source=gymvisual`, copy fields, set `muscle_group` from `target`.
2. Load NEW (200). Normalise names (rules in `DATASET_DOCUMENTATION.md` §6). Pair with OLD → write candidate pairs (~145) to `match_review.csv` with a score. Pairs with score ≥ 0.95 auto-accept; the rest need review. **Do not run the merge until the CSV is reviewed.**
3. Accepted pair: record takes NEW name, text, difficulty, `exercise_type`, video; `alt_source` = OLD; OLD translations kept with `i18n_status: stale`. Unpaired NEW (~55): new records.
4. Join planner + bespoke by name → fill `hykx_section`, `movement_type`, `joint_type`, `modality`, `difficulty` (planner level if NEW has none). Bespoke rows → `plans[]`, `is_free`. Unmatched plan rows → `plan_gaps.csv` (decision needed).
5. Normalise vocabularies (§3), remove duplicate names, fill `review_flags`.
6. Copy/rename media to `HX####` names: mp4 480/1080/4k, gif, thumb. Verify every path exists; list missing in `review_flags`.
7. Validate against the JSON Schema (generated from §2) and print counts per section, per source, per `review_flags`.

## 5. Backend implementation plan

| Phase | Work | Files | Output / done when |
|---|---|---|---|
| 0 | Client confirms: media licences, planner reuse, replace-vs-unify (Option D) | — | Written answers |
| 1 | Build script + schema + review CSV | new command, `resources/unified/` | Valid JSON, counts printed |
| 2 | Human review of match CSV and plan gaps | CSV | All pairs marked accept/reject; plan gaps resolved with client |
| 3 | Model migration: add to `Workout` — `source`, `source_id`, `hykx_section`, `exercise_type`, `difficulty`, `movement_type`, `joint_type`, `modality`, `description`, `video_url_480`, `video_url_hd`, `is_free`, `external_id` (`HX####`, unique); add `Meta` unique on `external_id` | `workout/models.py`, migration | Migrations apply on a copy of `db.sqlite3` |
| 4 | Update `seed_client_catalog.py` to read `resources/unified/exercises.unified.json`; match existing `Workout` rows by `external_id` first, then title; map `difficulty advanced → Workout.level "hard"`; `media.video["480"]` → `video_url`; keep old path as a fallback | seeder | Re-running seed is idempotent; no duplicate titles |
| 5 | Plans: load `plans[]` into `WorkoutPlan` / `WorkoutPlanDay` / `WorkoutPlanExercise` with `workout` FK to the catalog item; reuse `load_bespoke_plans.py` but resolve exercises by `external_id` | `load_bespoke_plans.py` | Every plan exercise row has `workout` set (except flagged gaps) |
| 6 | APIs: Browse Workouts filter `?section=upper\|lower\|core`; detail returns `description`, `difficulty`, `media` (480 list, 1080 detail); plan APIs return media and `is_free`; apply paywall: list open, opening a Browse workout Pro-only, plan exercises always free | `workout/serializers.py`, `views.py`, `urls.py` | Tests in `tests_client_requirements.py` extended |
| 7 | Media hosting: upload `media/` to object storage/CDN (Cloudinary is already used for `Workout.image` / `video`); set base URL in settings; never serve 4K to mobile | settings, deploy | App loads video from CDN URL |
| 8 | App (Flutter): use `section` for the three tabs, show `difficulty` badge, play MP4 with GIF fallback, English fallback for stale translations | `hawiisaac-main 2/` | Manual QA on the 3 tabs and both plans |
| 9 | QA + rollout: staging import, spot-check 50 random exercises (name ↔ media ↔ steps), then production | — | Sign-off |

Rough effort (one developer): phases 1–2: 2–3 days (review time excluded); phase 3–5: 2 days; phase 6: 2 days; phase 7: 1 day; phase 8: 2–3 days; phase 9: 1 day.

## 6. Acceptance checks

- Unique `id`, unique `name`, no source ids reused as `id`.
- Every exercise: `hykx_section`, `target`, at least one of video/gif, `attribution`.
- 100% of bespoke plan rows are either linked to a catalog exercise or listed in `plan_gaps.csv` with a decision.
- Counts per section reported: upper / lower / core / cardio; lower and core must each have ≥ the OLD counts (286 and 169) unless duplicates were removed.
- No exercise shows media from a different exercise (random 50-item visual check).

## 7. Risks

- **Licences** (Gym visual 180px + attribution; Vital EULA not read in detail) — Phase 0 blocker for production.
- **Stale translations** after replacing English text — flagged via `i18n_status`, show English fallback.
- **Plan gaps** — Legs day has no leg exercises and Home plan has gym moves; the client must correct the plan content or accept NEW/OLD substitutes.
- **Fuzzy matching errors** — mitigated by the review CSV; never auto-accept below 0.95.
- **DB**: existing `Workout` rows were created from OLD data by title; the `external_id` backfill must be a one-off command to avoid duplicates.
