# HYKX Client Requirements — Backend API Updates

This document describes the backend endpoints, access-control rules, and payload extensions added to support the client requirements across **Browse Workouts**, **Individual Workout & Set Logging**, **Equipment Scanning**, **New to Fitness?**, **My Progress**, and **Daily Activity**.

---

## 1. HYKX Pro Paywall Enforcement (`access_source`)

Workouts can be opened from multiple places in the app. The client passes `access_source` (and optional `plan_id` or `scan_id`) as query parameters on detail endpoints and in the JSON body on session endpoints:

- `access_source=browse` — Opened from **Browse Workouts**. **Requires an active HYKX Pro subscription.**
- `access_source=plan&plan_id=<id>` — Opened from **New to Fitness?** (always free).
- `access_source=scan&scan_id=<id>` — Opened from the user's own **Equipment Scan** (free within scan quota).

### Affected Endpoints
- `GET /api/workouts/<pk>/?access_source=...`
- `GET /api/v1/workouts/<pk>/?access_source=...`
- `GET /api/scan/<pk>/?access_source=...`
- `POST /api/workout-sessions/start/`
- `POST /api/workout-sessions/<pk>/add-exercise/`

### Paywall Error Response (`403 Forbidden`)
```json
{
  "detail": "Subscribe to HYKX Pro to open this workout, view full instructions, and log sets.",
  "code": "premium_required"
}
```

---

## 2. Save Workout (Pause & Resume Active Session)

Allows users to save their in-progress workout without finishing it, pausing the workout timer until the next set is logged.

- **`POST /api/workout-sessions/active/save/`** (alias: `POST /api/workout-sessions/<pk>/save/`)
  - **Auth:** Bearer Token required
  - **Behavior:** Saves elapsed `duration_seconds` and sets `status = "paused"`.
  - **Response (`200 OK`):** Standard `WorkoutSession` payload with:
    - `"status": "paused"`
    - `"is_paused": true`
    - `"has_active_session": true`
    - `"message": "Workout saved. You can resume anytime."`
- **`GET /api/workout-sessions/active/`** returns both `in_progress` and `paused` sessions.
- **`POST /api/workout-sessions/active/sets/`** automatically resumes a `paused` session back to `in_progress` without counting the paused break time.

---

## 3. Equipment Scan Quota (2 Free Scans) & AI Workout Plan

Free users receive **2 free equipment scans** with suggested exercises and an AI workout plan. After the 2nd scan, further scans require HYKX Pro.

### Check Scan Quota
- **`GET /api/scan/quota/`** (alias: `GET /api/equipment-scans/quota/`)
  - **Auth:** Bearer Token required
  - **Response (`200 OK` — Free User):**
    ```json
    {
      "is_pro": false,
      "free_limit": 2,
      "used": 1,
      "remaining": 1,
      "can_scan": true
    }
    ```
  - **Response (`200 OK` — HYKX Pro User):**
    ```json
    {
      "is_pro": true,
      "free_limit": 2,
      "used": 4,
      "remaining": null,
      "can_scan": true
    }
    ```

### Scan Equipment & Generate AI Workout Plan
- **`POST /api/scan/`**, **`POST /api/equipment-scans/`**, **`POST /api/v1/equipment/scan/`**
  - **Success Response (`200 OK`):** Includes `ai_workout_plan` and `scan_quota`:
    ```json
    {
      "scan_id": 12,
      "status": "completed",
      "match": { "equipment": { "id": 1, "title": "Barbell" }, "confidence": 0.95 },
      "recommended_exercises": [...],
      "ai_workout_plan": {
        "title": "Barbell AI Workout Plan",
        "summary": "...",
        "generated_by": "ai",
        "estimated_minutes": 35,
        "total_sets": 12,
        "warm_up": "...",
        "cool_down": "...",
        "exercises": [
          {
            "workout_id": 10,
            "title": "Barbell Bench Press",
            "sets": 3,
            "reps": "8-12",
            "rest": "60s",
            "notes": "...",
            "target_muscles": ["Chest", "Triceps"],
            "image": "https://..."
          }
        ]
      },
      "scan_quota": {
        "is_pro": false,
        "free_limit": 2,
        "used": 2,
        "remaining": 0,
        "can_scan": false
      }
    }
    ```
  - **Limit Reached (`403 Forbidden`):**
    ```json
    {
      "detail": "You have used your 2 free equipment scans. Subscribe to HYKX Pro for unlimited scans and AI workout plans.",
      "code": "scan_limit_reached",
      "scan_quota": {
        "is_pro": false,
        "free_limit": 2,
        "used": 2,
        "remaining": 0,
        "can_scan": false
      }
    }
    ```

---

## 4. New to Fitness? (Free Beginner Programmes)

- **`GET /api/plans/new-to-fitness/`** (alias: `GET /api/v1/plans/new-to-fitness/`)
  - **Auth:** Public (`AllowAny` — free for all users without HYKX Pro)
  - **Response (`200 OK`):**
    ```json
    {
      "gym": { "id": 1, "title": "...", "location": "gym", "schedule": [...], "exercises": [...] },
      "home": { "id": 2, "title": "...", "location": "home", "schedule": [...], "exercises": [...] }
    }
    ```

---

## 5. Progress Summary & Daily Activity Breakdown (`activities`)

- **`GET /api/progress/summary/?period=today|1w|1m`** (alias: `GET /api/v1/progress/summary/`)
  - Now includes an **`activities`** array alongside `summary`, `daily_breakdown`, and `sessions`, providing per-exercise sets, reps, weights (kg), muscle groups, and completion timestamps for **Daily Activity** and **My Progress**:
    ```json
    "activities": [
      {
        "type": "session",
        "id": 42,
        "title": "Barbell Bench Press",
        "completed_at": "2026-12-09T09:30:00Z",
        "duration_minutes": 25,
        "calories_burned": 180,
        "total_sets": 3,
        "total_volume_kg": 1800.0,
        "total_volume_display": "1,800 kg",
        "muscle_groups": ["Chest", "Triceps"],
        "exercises": [
          {
            "title": "Barbell Bench Press",
            "muscles": ["Chest", "Triceps"],
            "completed_at": "2026-12-09T09:30:00Z",
            "sets": [
              { "set_number": 1, "reps": 10, "weight_kg": 60.0 }
            ]
          }
        ]
      }
    ]
    ```
