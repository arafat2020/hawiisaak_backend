# HYKX Exercise Data — Technical Documentation

Date: 2026-12-22 · Scope: `hawiisaac-backend/resources/`
Companion to `HYKX_Dataset_Comparison_Report.pdf` (business comparison). This file documents the data itself so a developer can import and merge it.

## 1. Sources

| Source | Path | Role |
|---|---|---|
| OLD dataset | `exercises-dataset-main/data/exercises.json` (+ `images/`, `videos/`, `data/exercises.schema.json`) | Full exercise library, GIF media, 10 languages |
| NEW dataset | `vitalanimations_4k/VA.json` (+ `4k/`, `1080/`, `480/`, `license/`) | Premium library, MP4 media, English only |
| Bespoke plans | `bespoke_workout_plans.xlsx` | Gym and Home starter plans ("New to Fitness") |
| Planner | `resist_train_planner.xls` | Classification catalog (level, U/L/C, push/pull, modality, joint) |

## 2. OLD dataset — `exercises.json`

Array of 1,324 objects.

| Field | Type | Notes |
|---|---|---|
| `id` | string `"0001"` | Numeric string, **collides with NEW ids** |
| `name` | string | Lower case; 7 duplicate names; some have "(male)/(female)" |
| `category`, `body_part` | string | Always identical (upper arms, upper legs, back, waist, chest, shoulders, lower legs, lower arms, cardio, neck) |
| `equipment` | string | 25 values (body weight, dumbbell, cable, barbell, leverage machine, band, ...) |
| `target` | string | Main muscle (abs, pectorals, glutes, delts, ...) |
| `muscle_group` | string | Often **contradicts** `target` — do not use for filtering |
| `secondary_muscles` | string[] | |
| `instructions` | object lang→string | Languages: en, it, tr, es, ru, zh, hi, pl, ko, fr |
| `instruction_steps` | object lang→string[] | ~10 steps per language |
| `image`, `gif_url` | string | Relative paths, 180×180 px JPG / GIF |
| `media_id` | string | Suffix used in file names (e.g. `2gPfomN`) |
| `created_at`, `attribution` | string | Attribution: "© Gym visual — https://gymvisual.com/" |

Media rule (NOTICE.md): 180×180 only, attribution required, use governed by Gym visual terms.

## 3. NEW dataset — `VA.json`

Array of 200 objects, all fields always present.

| Field | Type | Notes |
|---|---|---|
| `exerciseId` | string `"0001"` | Collides with OLD ids (174 shared, 0 same exercise) |
| `name` | string | 1 duplicate name |
| `bodyPart` | string | upper arms 56, upper legs 43, shoulders 28, chest 24, back 24, waist 14, lower arms 6, cardio 3, lower legs 2 |
| `equipment` | string | 10 values; one contains free text in brackets (clean it) |
| `target`, `secondaryMuscles` | string / string[] | Consistent vocabulary |
| `difficulty` | enum | beginner 87, intermediate 99, advanced 14 |
| `category` | enum | strength 189, stretching 4, mobility 4, cardio 3 |
| `description` | string[1] | One paragraph |
| `instructions` | string[5] | Five steps, English |

Media: `{4k,1080,480}/<exerciseId>.mp4`, H.264, ~4.04 s, square (2160², 1080², 480²). Counts: 4k 198, 1080 200, 480 148. Missing in 4k: `0025`, `0037`. Total size 811 MB (4k 604 MB, 1080 174 MB, 480 33 MB). Licence: `license/Vital_Animations_EULA.pdf` (not reviewed in detail).

## 4. Spreadsheets

### 4.1 `bespoke_workout_plans.xlsx`
- **Plan Guide** (7 rows): Plan × Day → Push / Pull / Legs / Rest, with a text focus.
- **Workout Exercises** (59 rows): columns `ID, Muscle Group, Exercise, Level, U/L/C, P / P, Modality, Joint`.
  - `ID` is composite text, e.g. `Resistance|Push|01` (plan | day | position). Not an exercise key.
  - Gym plan 30 rows, Home plan 29 rows; 34 unique exercises; 25 exercises appear in both plans.
  - U/L/C: Upper 36, Core 21, Lower 2.

### 4.2 `resist_train_planner.xls`
- Single sheet "Exercise List". Rows 1–17 are instructions and web links; row 18 is the header; rows 19–288 are data (270 exercises, 268 unique).
- Same 8 columns as the bespoke file; the `ID` column is empty.
- U/L/C: Upper 166, Lower 63, Core 41. Level: Beginner 107, Advanced 92, Intermediate 71. Modality: FW 193, C 45, M 32. Joint: M 155, S 115.
- Legend: U/L/C = Upper/Lower/Core; P/P = Push/Pull/Static; Modality FW = free weights, C = cables, M = machine; Joint M = multi-joint, S = single-joint.

## 5. Key technical differences

1. **IDs are not comparable.** Join only by normalised name, never by id.
2. **Schemas differ** in casing and structure (`body_part` vs `bodyPart`, `instruction_steps{lang}` vs `instructions[]`).
3. **Muscle vocabularies differ** inside OLD itself (quads/quadriceps, delts/shoulders, traps/trapezius). Normalise once.
4. **Only the spreadsheets** carry Upper/Lower/Core, push/pull, joint type and modality.
5. **Only NEW** carries `difficulty`, `category`, `description` and HD video; **only OLD** carries translations.
6. **Spreadsheet muscle labels** ("Abdominals - Obliques", "Back - Lat.Dorsi/Rhomboids") are a third vocabulary.

## 6. Name-matching method (used for the plan coverage figures)

1. Lower-case; replace `-` and `/` with spaces; drop bracketed text and punctuation.
2. Remove stop words: `w, with, the, from, of, a, and, on, to, v, 2, 1, male, female`.
3. Unify synonyms: tricep→triceps, bicep→biceps, lever→machine, db→dumbbell, bb→barbell, plural→singular for curl/press/row/dip/squat/lunge/plank/crunch/raise.
4. Score = Jaccard overlap of the word sets. Tiers: **exact** = 1.0, **close** ≥ 0.75, **partial** 0.5–0.75 (manual check), **none** < 0.5.
5. Only exact and close are counted as confirmed.

Limitations: it ignores word order and meaning, so a long dataset name that contains the plan name can score as a false match, and different naming conventions ("Alternating Dumbbell Curl" vs "dumbbell alternate biceps curl") can hide real matches. Treat results as an estimate and review partials by hand.

## 7. Results summary

| Measure | Bespoke (59 rows) | Planner (270 rows) |
|---|---|---|
| Confirmed in OLD | 27 | 112 |
| Confirmed in NEW | 20 | 52 |
| Confirmed in either | 31 | 119 |
| Confirmed in both | 16 | 45 |
| Not confirmed in either | 28 (20 partial + 8 none) | 151 |

Bespoke, 34 unique exercises: confirmed OLD 15, NEW 11, either 17, both 9.
OLD ∩ NEW overlap: 135 exact name matches; about 145 of 200 NEW exercises have a close OLD match; about 55 are new-only.

## 8. Proposed unified model

```
exercise            id(uuid pk), name, hykx_section(Upper|Lower|Core|Cardio), body_part, target,
                    secondary_muscles[], equipment, level, category, movement_type(push|pull|static),
                    joint_type(multi|single), description, source(gymvisual|vital), source_id
exercise_text       exercise_id, lang, steps[]            -- OLD translations + NEW english
exercise_media      exercise_id, kind(mp4|gif|jpg), res(480|1080|4k|180), url, attribution
plan                id, name(Gym|Home), is_free=true
plan_day            id, plan_id, day_no, label(Push|Pull|Legs|Rest)
plan_day_exercise   plan_day_id, exercise_id, position
```

`hykx_section` rule: spreadsheet U/L/C when the exercise is listed there; otherwise body_part: waist → Core; upper legs, lower legs → Lower; cardio → Cardio; everything else → Upper.

## 9. Merge procedure

1. Import OLD as base, assign UUIDs, keep `source_id`.
2. Match NEW to OLD by normalised name; export candidates to CSV; a human confirms.
3. Confirmed: take NEW name/text/difficulty/media; keep OLD translations only if the English text is unchanged. Unmatched NEW: insert as new rows.
4. Load plans: match each bespoke exercise to the catalog (Appendix A of the PDF lists candidates), fix partial and no-match rows, then fill `plan_day_exercise`.
5. Enrich with planner fields (level, push/pull, joint, modality) by name match; fall back to rules above.
6. Normalise muscle and equipment vocabularies; drop duplicate names.
7. Upload media to object storage/CDN; list views use 480, detail views 1080; keep 4K offline.

## 10. Data issues to fix before import

- OLD: `muscle_group` vs `target` contradictions; 7 duplicate names; mixed muscle vocabulary.
- NEW: 1 duplicate name; equipment value with bracketed free text; some description/name wording mismatch (e.g. "cable upright seated row" described as "straight back seated row"); 4k missing for `0025`, `0037`; 480 missing for 52 exercises.
- Bespoke: Legs day has no quad/hamstring/glute exercises; Home plan contains barbell/assisted-machine moves; level labels look inconsistent.
- Planner: empty ID column; 2 duplicate "Tricep Pushdown" rows; reuse rights unknown.

## 11. Open questions

1. Do both media licences allow use in a paid app? (EULA PDF not read in detail.)
2. May the planner worksheet's exercise list be reused?
3. Replace OLD with NEW, or accept the unified catalog?
4. Will the client supply more clips for plan exercises that have no media?
