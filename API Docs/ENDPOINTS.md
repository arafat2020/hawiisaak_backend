# Hawiisaac API - Postman & Mobile Integration Guide

**Base URL**: `http://localhost:9003` (Docker container host mapping)  
**Alternative URL**: `http://127.0.0.1:9003`  
**API Documentation (Swagger UI)**: `http://localhost:9003/`  
**OpenAPI Schema**: `http://localhost:9003/api/schema/`

---

## Authentication Header
Except for public endpoints (such as Signup, Login, Password Reset, and Health Check), all endpoints require a JWT Bearer Token in the HTTP Authorization header:

```http
Authorization: Bearer <access_token>
```

---

## Table of Contents
1. [System Health Check](#1-system-health-check)
2. [Authentication & Account Management](#2-authentication--account-management)
3. [Dashboard & Streak Tracking](#3-dashboard--streak-tracking)
4. [Equipment Directory](#4-equipment-directory)
5. [Workouts & Exercises Catalog](#5-workouts--exercises-catalog)
6. [Bookmarks](#6-bookmarks)
7. [AI Equipment Scanning & AI Vision Recognition (OpenAI gpt-4o-mini)](#7-ai-equipment-scanning--gemini-flash-recognition)
8. [Workout Session Execution Lifecycle](#8-workout-session-execution-lifecycle)
9. [Workout Plans](#9-workout-plans)
10. [Guided Workout Plan & Logging Flow (4-Page Mobile Integration)](#10-guided-workout-plan--logging-flow-4-page-mobile-integration)
11. [Legacy Workout & Cardio Logs](#11-legacy-workout--cardio-logs)
12. [Admin Panel & Operations](#12-admin-panel--operations)

---

## 1. System Health Check

### Health & Diagnostics
Verify backend database connectivity and AI vision service status.

- **Method**: `GET`
- **URL**: `/api/health/`
- **Auth Required**: No
- **Response `200 OK`**:
```json
{
  "status": "ok",
  "checks": {
    "db": "ok",
    "db_equipment": 9,
    "db_workouts": 38,
    "api_key": "configured"
  }
}
```

---

## 2. Authentication & Account Management

### 2.1 User Signup
Register a new account. An OTP verification email is sent to the provided address.

- **Method**: `POST`
- **URL**: `/api/auth/signup/`
- **Headers**: `Content-Type: application/json`
- **Body (JSON)**:
```json
{
  "email": "athlete@example.com",
  "password": "SecurePassword123!",
  "username": "athlete_one",
  "gender": "male",
  "date_of_birth": "1998-05-20"
}
```
- **Response `201 Created`**:
```json
{
  "detail": "Verification code sent to your email."
}
```

---

### 2.2 Verify Email OTP
Verify email using the 6-digit OTP received via email.

- **Method**: `POST`
- **URL**: `/api/auth/verify-email/`
- **Headers**: `Content-Type: application/json`
- **Body (JSON)**:
```json
{
  "email": "athlete@example.com",
  "code": "123456"
}
```
- **Response `200 OK`**:
```json
{
  "detail": "Email verified successfully."
}
```

---

### 2.3 Resend Verification OTP
- **Method**: `POST`
- **URL**: `/api/auth/resend-otp/`
- **Body (JSON)**:
```json
{
  "email": "athlete@example.com"
}
```
- **Response `200 OK`**:
```json
{
  "detail": "New verification code sent."
}
```

---

### 2.4 User Login
Authenticate with email and password to receive JWT access and refresh tokens.

- **Method**: `POST`
- **URL**: `/api/auth/login/`
- **Body (JSON)**:
```json
{
  "email": "athlete@example.com",
  "password": "SecurePassword123!"
}
```
- **Response `200 OK`**:
```json
{
  "access": "eyJhbGciOiJIUzI1NiIsInR5cCI6...",
  "refresh": "eyJhbGciOiJIUzI1NiIsInR5cCI6...",
  "user": {
    "id": 1,
    "email": "athlete@example.com",
    "username": "athlete_one"
  }
}
```

---

### 2.5 Refresh JWT Token
Obtain a new access token using a valid refresh token.

- **Method**: `POST`
- **URL**: `/api/auth/token/refresh/`
- **Body (JSON)**:
```json
{
  "refresh": "<refresh_token>"
}
```
- **Response `200 OK`**:
```json
{
  "access": "eyJhbGciOiJIUzI1NiIsInR5cCI6..."
}
```

---

### 2.6 Unit Preferences
Retrieve or update metric / imperial measurement preferences.

- **GET** `/api/auth/units/`
  - **Headers**: `Authorization: Bearer <access_token>`
  - **Response `200 OK`**:
```json
{
  "weight": "kg",
  "distance": "km",
  "body_measurements": "cm"
}
```

- **PUT** `/api/auth/units/`
  - **Headers**: `Authorization: Bearer <access_token>`, `Content-Type: application/json`
  - **Body (JSON)**:
```json
{
  "weight": "lbs",
  "distance": "miles",
  "body_measurements": "in"
}
```
  - **Response `200 OK`**: updated units object.

---

### 2.6.1 Workout Profile Preferences
Retrieve or update personalized fitness goal, training level, location, weekly frequency, and session duration. These settings dynamically power the **Plans For You** (`for_you_plans`) recommendations on the Dashboard.

- **GET** `/api/auth/workout-profile/`
  - **Headers**: `Authorization: Bearer <access_token>`
  - **Response `200 OK`**:
```json
{
  "goal": "muscle_gain",
  "level": "intermediate",
  "location": "gym",
  "workout_days": 4,
  "session_duration": 45,
  "is_completed": true
}
```
*(If the user has not filled out all profile fields yet, `is_completed` is `false`)*

- **PUT** `/api/auth/workout-profile/`
  - **Headers**: `Authorization: Bearer <access_token>`, `Content-Type: application/json`
  - **Body (JSON)**:
```json
{
  "goal": "fat_loss",
  "level": "beginner",
  "location": "home",
  "workout_days": 3,
  "session_duration": 30
}
```
  - **Goal Options**: `muscle_gain`, `fat_loss`, `strength`, `endurance`, `general_fitness`
  - **Level Options**: `beginner`, `intermediate`, `advanced`
  - **Location Options**: `home`, `gym`
  - **Response `200 OK`**: updated profile object.

---

### 2.7 User Profile
Retrieve and edit user profile information and profile photo.

- **GET** `/api/auth/profile/`
  - **Headers**: `Authorization: Bearer <access_token>`
  - **Response `200 OK`**:
```json
{
  "id": 1,
  "username": "athlete_one",
  "email": "athlete@example.com",
  "name": "Alex Smith",
  "bio": "Calisthenics & Strength training enthusiast",
  "gender": "male",
  "date_of_birth": "1998-05-20",
  "profile_image": null
}
```

- **PATCH** `/api/auth/profile/`
  - **Headers**: `Authorization: Bearer <access_token>`, `Content-Type: application/json` (or `multipart/form-data`)
  - **Body (JSON)**:
```json
{
  "name": "Alex Smith",
  "bio": "Crushing fitness goals daily"
}
```

---

### 2.8 Password Reset Flow
1. **Request Code**: `POST /api/auth/forgot-password/`  
   Body: `{"email": "athlete@example.com"}`  
   Response: `{"detail": "Password reset code sent to your email."}`
2. **Verify Code**: `POST /api/auth/verify-reset-otp/`  
   Body: `{"email": "athlete@example.com", "code": "654321"}`  
   Response: `{"detail": "Reset code verified successfully."}`
3. **Set New Password**: `POST /api/auth/reset-password/`  
   Body: `{"email": "athlete@example.com", "code": "654321", "new_password": "NewStrongPassword456!", "confirm_password": "NewStrongPassword456!"}`  
   Response: `{"detail": "Password reset successfully."}`

---

### 2.9 Logout & Delete Account
- **Logout**: `POST /api/auth/logout/`  
  Body: `{"refresh": "<refresh_token>"}`  
  Response `200 OK`: `{"detail": "Logged out successfully."}`
- **Delete Account**: `DELETE /api/auth/delete-account/`  
  Body: `{"password": "SecurePassword123!"}`  
  Response `204 No Content`

---

## 3. Dashboard & Streak Tracking

### User Dashboard Summary & 4 Workouts Tabs
Returns user profile greeting, streak days, weekly completed workouts/goal, calories burned, recent activity list, and the complete data sets for all **4 Home Screen Workouts Tabs**:
1. **For You**: Personalized workouts based on bookmarks and fallback recommendations, plus `warm_up` and `perfect_for_home` sub-carousels.
2. **Browse**: Workouts categorized by equipment/type (e.g. Dumbbell, Cable, Machine, Cardio).
3. **Expert Tips**: Educational guides, form coaching, and training safety tips.
4. **Trending**: Top workouts ranked dynamically by athlete engagement (total logs + bookmarks).

- **Method**: `GET`
- **URL**: `/api/dashboard/`
- **Headers**: `Authorization: Bearer <access_token>`
- **Response `200 OK`**:
```json
{
  "username": "athlete_one",
  "name": "Tahmid",
  "initials": "TD",
  "profile_image": null,
  "greeting": "Good Morning",
  "streak_days": 14,
  "streak_display": "14 Days streak",
  "weekly_completed": 4,
  "weekly_goal": 5,
  "this_week_display": "4/5",
  "calories_burned": 2400,
  "calories_burned_display": "2.4k",
  "recent_activity": [
    {
      "id": 1,
      "workout_id": 11,
      "title": "Upper Body Push",
      "time": "Today",
      "duration_minutes": 52,
      "duration_display": "52 min",
      "subtitle": "Today , 52 min",
      "sets_count": 18,
      "sets_display": "18 sets"
    }
  ],
  "tabs": ["For You", "Browse", "Expert Tips", "Trending"],
  "workout_profile": {
    "goal": "fat_loss",
    "level": "beginner",
    "location": "home",
    "workout_days": 3,
    "session_duration": 30,
    "is_completed": true
  },
  "for_you": [
    {
      "id": 16,
      "title": "Bodyweight Squat",
      "image": null,
      "duration_minutes": 12,
      "duration_display": "12 min",
      "level": "beginner",
      "level_display": "Beginner",
      "subtitle": "12 min , Beginner",
      "is_bookmarked": false,
      "plan_id": null
    }
  ],
  "for_you_plans": [
    {
      "id": 1,
      "title": "Bodyweight Burn",
      "description": "High-intensity bodyweight circuit.",
      "image": null,
      "duration_minutes": 6,
      "duration_display": "6 min",
      "level": "beginner",
      "level_display": "BGN",
      "subtitle": "6 min • Beginner",
      "estimated_calories": 60,
      "calories_burn": 60,
      "equipment_note": "No equipment",
      "category": 5,
      "category_name": "Body Weight",
      "exercise_count": 8
    }
  ],
  "warm_up": [
    {
      "id": 15,
      "title": "5 Min Bodyweight Burn: Your Second Strength Class",
      "image": null,
      "duration_minutes": 6,
      "duration_display": "6 min",
      "level": "beginner",
      "level_display": "Beginner",
      "subtitle": "6 min , Beginner",
      "is_bookmarked": false,
      "plan_id": 1
    }
  ],
  "warm_up_plans": [
    {
      "id": 1,
      "title": "5 Min Bodyweight Burn: Your Second Strenght Class",
      "description": "High-intensity bodyweight circuit.",
      "image": null,
      "duration_minutes": 6,
      "duration_display": "6 min",
      "level": "beginner",
      "level_display": "BGN",
      "subtitle": "6 min • Warm Up • Beginner",
      "estimated_calories": 60,
      "calories_burn": 60,
      "equipment_note": "No equipment",
      "exercise_count": 5
    }
  ],
  "perfect_for_home": [
    {
      "id": 16,
      "title": "5 sets squats for increase leg strength.",
      "image": null,
      "duration_minutes": 15,
      "duration_display": "15 min",
      "level": "beginner",
      "level_display": "Beginner",
      "subtitle": "15 min , Beginner",
      "is_bookmarked": false,
      "plan_id": 3
    }
  ],
  "perfect_for_home_plans": [
    {
      "id": 3,
      "title": "5 sets squats for increase leg strength.",
      "description": "Targeted bodyweight squat progression.",
      "image": null,
      "duration_minutes": 15,
      "duration_display": "15 min",
      "level": "beginner",
      "level_display": "BGN",
      "subtitle": "15 min • Home Workout • Beginner",
      "estimated_calories": 110,
      "calories_burn": 110,
      "equipment_note": "No equipment",
      "exercise_count": 5
    }
  ],
  "browse": [
    {
      "name": "Dumbbell",
      "workouts": [
        {
          "id": 27,
          "title": "Dumbbell Standing Biceps Curl",
          "image": null,
          "duration_minutes": 25,
          "level": "beginner"
        }
      ],
      "plans": [
        {
          "id": 3,
          "title": "Upper Body Blast",
          "duration_minutes": 7,
          "duration_display": "7 min",
          "level_display": "INT",
          "subtitle": "7 min • Dumbbell • Intermediate",
          "category_name": "Dumbbell",
          "exercise_count": 8
        }
      ]
    }
  ],
  "browse_plans": [
    {
      "id": 1,
      "title": "Bodyweight Burn",
      "duration_minutes": 6,
      "duration_display": "6 min",
      "level_display": "BGN",
      "category_name": "Body Weight"
    }
  ],
  "expert_tips": [
    {
      "id": 1,
      "title": "Breathing Under Load: The Valsalva Maneuver",
      "content_type": "safety",
      "description": "Creating intra-abdominal pressure to protect the spine during heavy squats and deadlifts.",
      "content_url": "",
      "image": null,
      "created_at": "2026-09-26T16:00:00Z"
    }
  ],
  "trending": [
    {
      "id": 20,
      "title": "Barbell Curl",
      "image": null,
      "duration_minutes": 30,
      "level": "intermediate"
    }
  ],
  "trending_plans": [
    {
      "id": 1,
      "title": "Bodyweight Burn",
      "duration_minutes": 6,
      "duration_display": "6 min",
      "level_display": "BGN",
      "category_name": "Body Weight"
    }
  ],
  "plans": [
    {
      "id": 1,
      "title": "Bodyweight Burn",
      "duration_minutes": 6,
      "duration_display": "6 min",
      "level_display": "BGN",
      "category_name": "Body Weight",
      "exercise_count": 8
    }
  ]
}
```

---

### 3.2 Expert Tips & Educational Content
Dedicated endpoint to browse and filter educational articles, training guides, form coaching, and safety advice.

- **Method**: `GET`
- **URL**: `/api/expert-tips/`
- **Headers**: `Authorization: Bearer <access_token>`
- **Optional Query Parameters**:
  - `content_type`: `guide`, `article`, `video`, `safety`
  - `equipment`: Equipment ID
- **Response `200 OK`**:
```json
[
  {
    "id": 1,
    "title": "Breathing Under Load: The Valsalva Maneuver",
    "content_type": "safety",
    "description": "Creating intra-abdominal pressure to protect the spine during heavy squats and deadlifts.",
    "content_url": "",
    "image": null,
    "created_at": "2026-09-26T16:00:00Z"
  }
]
```

---

### 3.3 Dedicated Tab Endpoints
If your mobile screen loads tab data independently or supports pull-to-refresh per tab:

- **For You**:
  - Workouts: `GET /api/dashboard/for-you/`
  - Plans: `GET /api/dashboard/for-you/plans/` (or `/api/dashboard/for-you/?type=plans`)
- **Browse**:
  - Workouts & Plans: `GET /api/dashboard/browse/` (returns categories with both `workouts` and `plans`)
  - Plans only: `GET /api/dashboard/browse/plans/` (or `/api/dashboard/browse/?type=plans`)
- **Expert Tips**: `GET /api/dashboard/expert-tips/` or `GET /api/expert-tips/`
- **Trending**:
  - Workouts: `GET /api/dashboard/trending/` or `GET /api/trending/`
  - Plans: `GET /api/dashboard/trending/plans/` or `GET /api/trending/plans/`
- **All Plans**: `GET /api/dashboard/plans/` or `GET /api/plans/`
- **Plan Details by ID**: `GET /api/dashboard/plans/<id>/` or `GET /api/plans/<id>/`

---

### 3.4 Expert Tip Details by ID
Retrieve full guide text, coaching advice, content URL, and equipment linkage for a specific expert tip.

- **Method**: `GET`
- **URL**:
  - `/api/expert-tips/<id>/` (Primary)
  - `/api/educational-content/<id>/` (Alias)
  - `/api/dashboard/expert-tips/<id>/` (Convenience route)
- **Headers**: `Authorization: Bearer <access_token>` (Optional)
- **Response `200 OK`**:
```json
{
  "id": 1,
  "title": "Breathing Under Load: The Valsalva Maneuver",
  "content_type": "safety",
  "description": "Creating intra-abdominal pressure to protect the spine during heavy squats and deadlifts.",
  "content_url": "",
  "image": null,
  "equipment_details": [
    {
      "id": 16,
      "title": "Barbell",
      "name": "Barbell",
      "image": "http://res.cloudinary.com/.../barbell.jpg"
    }
  ],
  "created_at": "2026-09-26T16:00:00Z"
}
```

---

### 3.5 Get Workout Details by ID (All Dashboard Items)
Every workout displayed in `for_you`, `warm_up`, `perfect_for_home`, `browse[].workouts`, and `trending` can be retrieved with its complete metadata, step-by-step instructions, target muscles, equipment, and sets/reps recommendations:

- **Method**: `GET`
- **URL**:
  - `/api/workouts/<id>/` (Primary catalog detail)
  - `/api/exercises/<id>/` (Alias)
  - `/api/dashboard/<id>/` (Direct dashboard convenience route)
  - `/api/dashboard/workout/<id>/` (Direct dashboard convenience route)
- **Headers**: `Authorization: Bearer <access_token>` (Optional)
- **Response `200 OK`**: returns complete `WorkoutDetailSerializer` object.

---

## 4. Equipment Directory

### 4.1 List Equipment
Retrieve gym equipment supported by the platform.

- **Method**: `GET`
- **URL**: `/api/equipment/`
- **Headers**: `Authorization: Bearer <access_token>`
- **Response `200 OK`**:
```json
[
  {
    "id": 1,
    "name": "Barbell",
    "description": "Standard Olympic barbell for heavy compound lifts.",
    "image": "http://res.cloudinary.com/.../barbell.jpg",
    "created_at": "2026-09-20T05:00:00Z"
  },
  {
    "id": 2,
    "name": "Dumbbell",
    "description": "Adjustable or fixed dumbbells for unilateral work.",
    "image": "http://res.cloudinary.com/.../dumbbell.jpg",
    "created_at": "2026-09-20T05:00:00Z"
  }
]
```

### 4.2 Equipment Details
- **Method**: `GET`
- **URL**: `/api/equipment/<id>/`
- **Headers**: `Authorization: Bearer <access_token>`

---

## 5. Workouts & Exercises Catalog

### 5.1 List Exercises / Workouts
Supports filtering and searching across exercises. Both `/api/workouts/` and `/api/exercises/` are supported aliases.

- **Method**: `GET`
- **URL**: `/api/workouts/` (or `/api/exercises/`)
- **Headers**: `Authorization: Bearer <access_token>`
- **Query Parameters (Optional)**:
  - `search`: Case-insensitive text search on workout title (e.g. `?search=curl` or `?search=bench`)
  - `equipment`: Filter by Equipment ID (e.g. `?equipment=1`)
  - `category`: Filter by Category ID
  - `flag`: `gym` or `home`
  - `level`: `beginner`, `intermediate`, `hard`
  - `muscle`: Target muscle name (e.g. `Biceps`, `Chest`, `Legs`)
- **Response `200 OK`**:
```json
[
  {
    "id": 1,
    "title": "Barbell Curl",
    "image": "http://res.cloudinary.com/.../barbell_curl.jpg",
    "video": null,
    "duration_minutes": 15,
    "level": "beginner",
    "flag": "gym",
    "sets": "3-4",
    "reps": "8-12",
    "rest": "60s",
    "target_muscles": ["Biceps", "Forearms"],
    "is_bookmarked": false,
    "category": 1,
    "equipment": [1]
  }
]
```

---

### 5.2 Exercise Detail
Returns complete metadata, step-by-step instructions, associated equipment, and target recommendation for session tracking.

- **Method**: `GET`
- **URL**: `/api/workouts/<id>/` (or `/api/exercises/<id>/`)
- **Headers**: `Authorization: Bearer <access_token>`
- **Response `200 OK`**:
```json
{
  "id": 1,
  "name": "Barbell Curl",
  "title": "Barbell Curl",
  "difficulty": "beginner",
  "level": "beginner",
  "duration_minutes": 15,
  "flag": "gym",
  "muscles": ["Biceps", "Forearms"],
  "target_muscles": ["Biceps", "Forearms"],
  "equipment_details": [
    {
      "id": 1,
      "name": "Barbell",
      "description": "Standard Olympic barbell for heavy compound lifts.",
      "image": "http://res.cloudinary.com/.../barbell.jpg"
    }
  ],
  "recommendation": {
    "sets": 3,
    "reps": 10,
    "rest_seconds": 60
  },
  "instructions": [
    {
      "step_number": 1,
      "title": "Setup",
      "description": "Stand tall holding a barbell with an underhand shoulder-width grip."
    },
    {
      "step_number": 2,
      "title": "Execution",
      "description": "Curl the barbell upward toward chest height contracting your biceps, then lower with control."
    }
  ],
  "is_bookmarked": false
}
```

---

## 6. Bookmarks

### 6.1 Toggle Workout Bookmark
Bookmark or unbookmark an exercise.

- **Method**: `POST`
- **URL**: `/api/workouts/<id>/bookmark/`
- **Headers**: `Authorization: Bearer <access_token>`
- **Response `200 OK`**:
```json
{
  "workout_id": 1,
  "is_bookmarked": true,
  "message": "Workout bookmarked."
}
```

### 6.2 List Bookmarked Workouts
- **Method**: `GET`
- **URL**: `/api/bookmarks/`
- **Headers**: `Authorization: Bearer <access_token>`
- **Response `200 OK`**: list of bookmarked workouts.

---






<!-- START HERE -->
=============================================
=============================================
=============================================




## 7. AI Equipment Scanning & AI Vision Recognition (OpenAI gpt-4o-mini)

### 7.1 Scan Equipment Image
Upload a photo of gym equipment. AI Vision (OpenAI gpt-4o-mini) identifies the equipment name and confidence score. The backend matches it against the database and returns matched equipment, recommended exercises, and educational content.

- **Method**: `POST`
- **URL**: `/api/equipment-scans/` (or `/api/scan/`)
- **Headers**:
  - `Authorization: Bearer <access_token>`
  - `Content-Type: multipart/form-data`
- **Body (form-data)**:
  - `image`: `<binary image file>` (JPEG, PNG, WEBP)
- **Response `200 OK` (High Confidence Match)**:
```json
{
  "scan_id": 42,
  "status": "completed",
  "match": {
    "id": 1,
    "name": "Barbell",
    "description": "Standard Olympic barbell for heavy compound lifts.",
    "image": "http://res.cloudinary.com/.../barbell.jpg",
    "confidence": 0.95
  },
  "recommended_exercises": [
    {
      "id": 1,
      "title": "Barbell Curl",
      "level": "beginner",
      "target_muscles": ["Biceps", "Forearms"],
      "sets": "3-4",
      "reps": "8-12",
      "rest": "60s"
    },
    {
      "id": 4,
      "title": "Feet Flat Bench Press",
      "level": "intermediate",
      "target_muscles": ["Chest", "Triceps"],
      "sets": "3-5",
      "reps": "6-10",
      "rest": "90s"
    }
  ],
  "recommended_content": [
    {
      "id": 1,
      "title": "Beginner Barbell Guide",
      "content_type": "article",
      "summary": "Master grip, stance, and bar path fundamentals."
    },
    {
      "id": 2,
      "title": "How to Bench Press with Proper Form",
      "content_type": "guide",
      "summary": "Step-by-step setup to maximize strength safely."
    }
  ]
}
```

- **Response `200 OK` (Low Confidence / Ambiguous)**:
When confidence is below 0.60 or AI is unsure, status is `low_confidence`. The mobile UI presents manual selection:
```json
{
  "scan_id": 43,
  "status": "low_confidence",
  "detected_name": "Metal Bar",
  "confidence": 0.45,
  "message": "Equipment detected with low confidence. Please select the correct equipment manually.",
  "match": null,
  "recommended_exercises": [],
  "recommended_content": []
}
```

---

### 7.2 Manual Equipment Selection After Scan
If a scan returned `low_confidence`, the user picks the equipment manually from the catalog.

- **Method**: `POST`
- **URL**: `/api/equipment-scans/<scan_id>/select/` (or `/api/scan/<scan_id>/select/`)
- **Headers**:
  - `Authorization: Bearer <access_token>`
  - `Content-Type: application/json`
- **Body (JSON)**:
```json
{
  "equipment_id": 1
}
```
- **Response `200 OK`**:
```json
{
  "scan_id": 43,
  "status": "completed",
  "match": {
    "id": 1,
    "name": "Barbell",
    "description": "Standard Olympic barbell for heavy compound lifts.",
    "confidence": 1.0
  },
  "recommended_exercises": [ ... ],
  "recommended_content": [ ... ]
}
```

---

## 8. Workout Session Execution Lifecycle

The server is authoritative for tracking active workout duration, sets, cardio, calories, and streak calculation.

> [!IMPORTANT]
> **Session Ownership & User Isolation:**
> Workout sessions belong strictly to the authenticated user (`request.user`). Attempting to access or modify a session belonging to another user (or a session that does not exist) will return `404 Not Found` (`{"detail": "Workout session not found."}`).
> 
> **Active Session Convenience Routes:**
> In addition to explicit IDs (`/api/workout-sessions/<session_id>/...`), you can use `/active/` (e.g. `/api/workout-sessions/active/add-exercise/`). This automatically operates on your currently active session without requiring manual ID substitution in Postman or client state!

```mermaid
stateDiagram-v2
    [*] --> InProgress: POST /api/workout-sessions/start/
    InProgress --> InProgress: POST /api/workout-sessions/{id or active}/add-exercise/
    InProgress --> InProgress: POST /api/workout-sessions/{id or active}/sets/
    InProgress --> InProgress: POST /api/workout-sessions/{id or active}/cardio/
    InProgress --> InProgress: POST /api/workout-sessions/{id or active}/exercises/{ex_id}/complete/
    InProgress --> Completed: POST /api/workout-sessions/{id or active}/finish/
    Completed --> [*]
```

---

### 8.1 Start Workout Session
Initiate a new live workout session. If an active session is already in progress, that session is returned.

- **Method**: `POST`
- **URL**: `/api/workout-sessions/start/` (or `POST /api/workout-sessions/`)
- **Headers**: `Authorization: Bearer <access_token>`, `Content-Type: application/json`
- **Body (JSON - Optional)**:
```json
{
  "workout_id": 1
}
```
- **Response `201 Created` / `200 OK`**:
```json
{
  "id": 10,
  "user": 1,
  "status": "in_progress",
  "started_at": "2026-09-20T05:10:00Z",
  "completed_at": null,
  "duration_seconds": 0,
  "calories_burned": 0,
  "exercises": [
    {
      "id": 15,
      "exercise": {
        "id": 1,
        "title": "Barbell Curl",
        "level": "beginner",
        "target_muscles": ["Biceps", "Forearms"]
      },
      "status": "in_progress",
      "notes": "",
      "sets": [],
      "cardio_logs": []
    }
  ]
}
```

---

### 8.2 Get Active Session
Check whether the user currently has an ongoing workout session.

- **Method**: `GET`
- **URL**: `/api/workout-sessions/active/`
- **Headers**: `Authorization: Bearer <access_token>`
- **Response `200 OK` (Active Session Exists)**:
```json
{
  "session_id": 10,
  "id": 10,
  "title": "Bodyweight Burn",
  "status": "in_progress",
  "has_active_session": true,
  "timer_display": "24:13",
  "total_exercises": 5,
  "completed_exercises": 1,
  "elapsed_seconds": 1453,
  "calories_burned": 60,
  "exercises": [
    {
      "id": 1,
      "exercise_id": 4,
      "title": "Squat Jump",
      "subtitle": "Legs • Power",
      "status": "in_progress",
      "is_done": false,
      "target_time_seconds": 45,
      "time_display": "45s",
      "target_minutes": "00",
      "target_seconds": "45",
      "timer_presets": ["00", "45"]
    }
  ]
}
```
- **Response `200 OK` (No Active Session — Page 4 Empty State)**:
```json
{
  "active_session": null,
  "has_active_session": false,
  "detail": "No active workout session found.",
  "message": "Add any workout to show your log"
}
```

---

### 8.3 Get Session Details
Fetch complete session state including all exercises, completed sets, cardio entries, and notes.

- **Method**: `GET`
- **URL**: `/api/workout-sessions/<session_id>/`
- **Headers**: `Authorization: Bearer <access_token>`
- **Response `200 OK`**: session object.

---

### 8.4 Add Exercise to Active Session
Add another exercise into the currently active session.

- **Method**: `POST`
- **URL**: `/api/workout-sessions/active/add-exercise/` OR `/api/workout-sessions/<session_id>/add-exercise/`
- **Headers**: `Authorization: Bearer <access_token>`, `Content-Type: application/json`
- **Body (JSON)**:
```json
{
  "exercise_id": 25
}
```
- **Response `200 OK` / `201 Created`**:
```json
{
  "id": 16,
  "session": 10,
  "exercise": {
    "id": 25,
    "title": "Feet Flat Bench Press"
  },
  "status": "in_progress",
  "sets": [],
  "cardio_logs": []
}
```

---

### 8.5 Log Strength Set
Record weight and reps for an exercise within the session.

- **Method**: `POST`
- **URL**: `/api/workout-sessions/active/sets/` OR `/api/workout-sessions/<session_id>/sets/`
- **Headers**: `Authorization: Bearer <access_token>`, `Content-Type: application/json`
- **Body (JSON)**:
```json
{
  "exercise_id": 25,
  "set_number": 1,
  "reps": 12,
  "weight_kg": 30.0,
  "is_completed": true
}
```
- **Response `201 Created`**:
```json
{
  "id": 25,
  "session_exercise": 15,
  "set_number": 1,
  "reps": 12,
  "weight_kg": "30.00",
  "is_completed": true,
  "logged_at": "2026-09-20T05:15:20Z"
}
```

---

### 8.6 Log Cardio Within Session
Record cardio metrics (treadmill, rowing machine, etc.) inside the workout session.

- **Method**: `POST`
- **URL**: `/api/workout-sessions/active/cardio/` OR `/api/workout-sessions/<session_id>/cardio/`
- **Headers**: `Authorization: Bearer <access_token>`, `Content-Type: application/json`
- **Body (JSON)**:
```json
{
  "exercise_id": 18,
  "duration_seconds": 900,
  "distance_km": 2.50,
  "speed_kmh": 10.0,
  "resistance_level": 5
}
```
- **Response `201 Created`**:
```json
{
  "id": 8,
  "session_exercise": 15,
  "duration_seconds": 900,
  "distance_km": "2.50",
  "speed_kmh": "10.00",
  "resistance_level": 5,
  "logged_at": "2026-09-20T05:25:00Z"
}
```

---

### 8.7 Update Exercise Notes
Add or update personal notes for an exercise within the session.

- **Method**: `POST`
- **URL**: `/api/workout-sessions/active/notes/` OR `/api/workout-sessions/<session_id>/notes/`
- **Headers**: `Authorization: Bearer <access_token>`, `Content-Type: application/json`
- **Body (JSON)**:
```json
{
  "exercise_id": 25,
  "notes": "Felt great on 30kg; attempt 32.5kg next session."
}
```
- **Response `200 OK`**:
```json
{
  "exercise_id": 25,
  "notes": "Felt great on 30kg; attempt 32.5kg next session."
}
```

---

### 8.8 Complete Specific Exercise
Mark an exercise within the session as completed before finishing the entire session.

- **Method**: `POST`
- **URL**: `/api/workout-sessions/active/exercises/<exercise_id>/complete/` OR `/api/workout-sessions/<session_id>/exercises/<exercise_id>/complete/`
- **Headers**: `Authorization: Bearer <access_token>`
- **Response `200 OK`**:
```json
{
  "exercise_id": 25,
  "status": "completed",
  "completed_at": "2026-09-20T05:30:00Z"
}
```

---

### 8.9 Finish Workout Session
Concludes the session. The server calculates total elapsed duration, completed sets, cardio distance, and calories burned. It automatically records a `WorkoutLog` and updates the user's daily streak.

- **Method**: `POST`
- **URL**: `/api/workout-sessions/active/finish/` OR `/api/workout-sessions/<session_id>/finish/`
- **Headers**: `Authorization: Bearer <access_token>`
- **Response `200 OK`**:
```json
{
  "id": 10,
  "user": 1,
  "status": "completed",
  "started_at": "2026-09-20T05:10:00Z",
  "completed_at": "2026-09-20T05:42:00Z",
  "duration_seconds": 1920,
  "calories_burned": 242,
  "exercises": [ ... ]
}
```

---

### 8.10 Workout History
Retrieve past completed workout sessions.

- **Method**: `GET`
- **URL**: `/api/workout-sessions/history/`
- **Headers**: `Authorization: Bearer <access_token>`
- **Response `200 OK`**: paginated list of completed sessions.

---

## 9. Workout Plans

### 9.1 List Workout Plans
Retrieve all active guided training programs. Available publicly or authenticated.

- **Method**: `GET`
- **URL**:
  - `/api/plans/` (Primary)
  - `/api/dashboard/plans/` (Dashboard route)
- **Headers**: `Authorization: Bearer <access_token>` (Optional)
- **Response `200 OK`**:
```json
[
  {
    "id": 1,
    "title": "Bodyweight Burn",
    "description": "A high-intensity bodyweight circuit designed to burn calories and build endurance with zero equipment.",
    "image": null,
    "total_time_seconds": 360,
    "duration_minutes": 6,
    "duration_display": "6 min",
    "level": "beginner",
    "level_display": "BGN",
    "estimated_calories": 60,
    "calories_burn": 60,
    "equipment_note": "No equipment",
    "category": 5,
    "category_name": "Body Weight",
    "subtitle": "6 min • Body Weight • Beginner",
    "exercise_count": 8
  }
]
```

### 9.2 Workout Plan Detail
Retrieve full plan details including target calories, equipment requirement, subtitle, and ordered exercise list with subtitles, durations, and direct workout linkage (`workout_id`).

- **Method**: `GET`
- **URL**:
  - `/api/plans/<id>/` (Primary)
  - `/api/dashboard/plans/<id>/` (Dashboard route)
- **Headers**: `Authorization: Bearer <access_token>` (Optional)
- **Response `200 OK`**:
```json
{
  "id": 1,
  "title": "Bodyweight Burn",
  "description": "A high-intensity bodyweight circuit designed to burn calories and build endurance with zero equipment.",
  "image": null,
  "total_time_seconds": 720,
  "duration_minutes": 12,
  "level": "beginner",
  "level_display": "BGN",
  "estimated_calories": 60,
  "calories_burn": 60,
  "equipment_note": "No equipment",
  "category": 2,
  "category_name": "Body warm-up",
  "subtitle": "No equipment • Body warm-up • Beginner",
  "exercise_count": 5,
  "exercises": [
    {
      "id": 1,
      "order": 1,
      "title": "Squat Jump",
      "subtitle": "Legs • Power",
      "target_muscles": ["Legs", "Power"],
      "description": "Explode upward from a squat position, landing softly.",
      "time_seconds": 45,
      "time_display": "45s"
    },
    {
      "id": 2,
      "order": 2,
      "title": "Push-Up",
      "subtitle": "Chest • Triceps",
      "target_muscles": ["Chest", "Triceps"],
      "description": "Lower your chest to the floor keeping body straight, then push back up.",
      "time_seconds": 45,
      "time_display": "45s"
    },
    {
      "id": 3,
      "order": 3,
      "title": "Mountain Climber",
      "subtitle": "Core • Cardio",
      "target_muscles": ["Core", "Cardio"],
      "description": "Drive knees alternatively toward chest in a push-up position.",
      "time_seconds": 45,
      "time_display": "45s"
    },
    {
      "id": 4,
      "order": 4,
      "title": "Glute Bridge",
      "subtitle": "Glutes • Hamstrings",
      "target_muscles": ["Glutes", "Hamstrings"],
      "description": "Lie on your back and drive hips upward squeezing glutes.",
      "time_seconds": 45,
      "time_display": "45s"
    },
    {
      "id": 5,
      "order": 5,
      "title": "Plank Hold",
      "subtitle": "Core • Abs",
      "target_muscles": ["Core", "Abs"],
      "description": "Maintain straight body alignment on forearms and toes.",
      "time_seconds": 45,
      "time_display": "45s"
    }
  ]
}
```

### 9.3 Mark Plan as Complete
- **Method**: `POST`
- **URL**: `/api/plans/<id>/complete/`
- **Headers**: `Authorization: Bearer <access_token>`
- **Response `200 OK`**: `{"detail": "Workout plan marked as complete."}`

---

## 10. Guided Workout Plan & Logging Flow (4-Page Mobile Integration)

This section details the end-to-end integration flow across the **4 specific mobile screens** from the UI wireframes:
1. **Page 1: Workout Plan Overview (`body weight burn`)**
2. **Page 2: Guided Session Execution (Step 1 `Squat Jump` Active)**
3. **Page 3: Guided Session Execution (Step 1 `Done`, Step 2 `Push-Up` Active)**
4. **Page 4: Logging Empty State (`Add any workout to show your log`)**

```mermaid
flowchart LR
    P1["Page 1: Plan Overview<br/>GET /api/plans/{id}/"] -->|Tap 'Start Exercise'<br/>POST /api/workout-sessions/start/| P2["Page 2: Step 1 Active<br/>status: 'in_progress'<br/>timer_presets: ['00', '45']"]
    P2 -->|Tap 'Next'<br/>POST /exercises/{id}/complete/| P3["Page 3: Step 1 'Done', Step 2 Active<br/>Step 1: is_done=true<br/>Step 2: in_progress"]
    P3 -->|Tap 'Finish workout'<br/>POST /finish/| Done["Session Completed<br/>Streak & Calories Updated"]
    Empty["Page 4: Empty Logging State<br/>GET /api/workout-sessions/active/"] -.->|has_active_session: false<br/>active_session: null| EmptyUI["Render: 'Add any workout to show your log'"]
```

### Step 1 (Page 1): Render Workout Plan Overview (`body weight burn`)
* **Endpoint**: `GET /api/plans/<plan_id>/`
* **Headers**: `Authorization: Bearer <access_token>`
* **UI Elements Mapping**:
  | Wireframe UI Element | Backend Response Field | Example Value |
  | :--- | :--- | :--- |
  | Header Back Title | `category_name` | `"Body warm-up"` |
  | Plan Title | `title` | `"Bodyweight Burn"` |
  | Subtitle Line | `subtitle` or `equipment_note • category_name • level` | `"No equipment • Chest • Beginner"` |
  | Stat Card 1 | `calories_burn` or `estimated_calories` | `60` (`60 CAL BURN`) |
  | Stat Card 2 | `exercise_count` | `5` (`5 EXERCISES`) |
  | Stat Card 3 | `level_display` | `"BGN"` (`BGN LEVEL`) |
  | Exercise Number Badge | `exercises[i].order` | `1`, `2`, `3`, `4`, `5` |
  | Exercise Title | `exercises[i].title` | `"Squat Jump"`, `"Push-Up"`, etc. |
  | Exercise Subtitle | `exercises[i].subtitle` | `"Legs • Power"`, `"Chest • Triceps"` |
  | Exercise Duration | `exercises[i].time_display` | `"45s"` |

---

### Step 2 (Page 1 ➔ Page 2): Start Guided Session
When the user taps the dark pill button **`Start Exercise`** on Page 1:

* **Method**: `POST`
* **URL**: `/api/workout-sessions/start/`
* **Headers**: `Authorization: Bearer <access_token>`, `Content-Type: application/json`
* **Body (JSON)**:
```json
{
  "plan_id": 1,
  "resume": false
}
```
> [!TIP]
> Setting `"resume": false` guarantees a fresh session is started for this plan rather than resuming an unrelated prior session.

* **Response `201 Created`**:
```json
{
  "session_id": 12,
  "id": 12,
  "title": "Bodyweight Burn",
  "status": "in_progress",
  "has_active_session": true,
  "timer_display": "00:00",
  "total_exercises": 5,
  "completed_exercises": 0,
  "exercises": [
    {
      "id": 31,
      "exercise_id": 10,
      "title": "Squat Jump",
      "subtitle": "Legs • Power",
      "order": 1,
      "status": "in_progress",
      "is_done": false,
      "target_time_seconds": 45,
      "time_display": "45s",
      "target_minutes": "00",
      "target_seconds": "45",
      "timer_presets": ["00", "45"]
    },
    {
      "id": 32,
      "exercise_id": 11,
      "title": "Push-Up",
      "subtitle": "Chest • Triceps",
      "order": 2,
      "status": "pending",
      "is_done": false,
      "time_display": "45s"
    },
    {
      "id": 33,
      "exercise_id": 12,
      "title": "Mountain Climber",
      "subtitle": "Core • Cardio",
      "order": 3,
      "status": "pending",
      "is_done": false,
      "time_display": "45s"
    },
    {
      "id": 34,
      "exercise_id": 13,
      "title": "Glute Bridge",
      "subtitle": "Glutes • Hamstrings",
      "order": 4,
      "status": "pending",
      "is_done": false,
      "time_display": "45s"
    },
    {
      "id": 35,
      "exercise_id": 14,
      "title": "Plank Hold",
      "subtitle": "Core • Abs",
      "order": 5,
      "status": "pending",
      "is_done": false,
      "time_display": "45s"
    }
  ]
}
```
* **Frontend Rendering Logic for Page 2**:
  * Top right badge renders session timer: `timer_display` or live tick based on `started_at` (e.g. `24:13`).
  * Find exercise where `status === 'in_progress'` (Exercise 1: `Squat Jump`):
    * Render expanded card.
    * Interval chips render `timer_presets[0]` (`"00"`) and `timer_presets[1]` (`"45"`).
    * Render dark pill button **`Next`**.
  * Filter exercises where `status === 'pending'` (Exercises 2 to 5):
    * Render compact list rows below with order number, title, subtitle (`Chest • Triceps`), and duration (`45s`).
  * Bottom teal button renders **`Finish workout`**.

---

### Step 3 (Page 2 ➔ Page 3): Advance Exercise via `Next` Button
When the user finishes the active exercise (`Squat Jump`) and taps **`Next`**:

* **Method**: `POST`
* **URL**: `/api/workout-sessions/active/exercises/<session_exercise_id>/complete/`  
  *(Both session exercise entry ID `id=31` and catalog `exercise_id=10` are supported)*
* **Headers**: `Authorization: Bearer <access_token>`
* **Response `200 OK`**:
```json
{
  "session_id": 12,
  "status": "in_progress",
  "has_active_session": true,
  "completed_exercises": 1,
  "total_exercises": 5,
  "exercises": [
    {
      "id": 31,
      "title": "Squat Jump",
      "subtitle": "Legs • Power",
      "order": 1,
      "status": "completed",
      "is_done": true,
      "time_display": "45s"
    },
    {
      "id": 32,
      "title": "Push-Up",
      "subtitle": "Chest • Triceps",
      "order": 2,
      "status": "in_progress",
      "is_done": false,
      "target_time_seconds": 45,
      "target_minutes": "00",
      "target_seconds": "45",
      "timer_presets": ["00", "45"]
    },
    {
      "id": 33,
      "title": "Mountain Climber",
      "subtitle": "Core • Cardio",
      "order": 3,
      "status": "pending",
      "is_done": false,
      "time_display": "45s"
    },
    {
      "id": 34,
      "title": "Glute Bridge",
      "subtitle": "Glutes • Hamstrings",
      "order": 4,
      "status": "pending",
      "is_done": false,
      "time_display": "45s"
    },
    {
      "id": 35,
      "title": "Plank Hold",
      "subtitle": "Core • Abs",
      "order": 5,
      "status": "pending",
      "is_done": false,
      "time_display": "45s"
    }
  ]
}
```
* **Frontend Rendering Logic for Page 3**:
  * Step 1 (`is_done === true`): Render collapsed row with title, subtitle (`Legs • Power`), and right teal badge **`Done`**.
  * Step 2 (`status === 'in_progress'`): Automatically becomes the new expanded active card with interval chips `[ 00 ]` `[ 45 ]` and **`Next`** button.
  * Steps 3 to 5 remain in the pending list below.

---

### Step 4 (Page 4): Render Empty Logging State
When the user taps the center **`+ Log`** button on the bottom navigation bar and has no active workout in progress:

* **Method**: `GET`
* **URL**: `/api/workout-sessions/active/`
* **Headers**: `Authorization: Bearer <access_token>`
* **Response `200 OK`**:
```json
{
  "active_session": null,
  "has_active_session": false,
  "detail": "No active workout session found.",
  "message": "Add any workout to show your log"
}
```
* **Frontend Rendering Logic**:
  * Check:
    ```javascript
    if (!response.data.has_active_session || response.data.active_session === null) {
      // Render Page 4 Empty State View
      return <EmptyLoggingState message={response.data.message || "Add any workout to show your log"} />;
    } else {
      // Render Active Guided Session (Page 2 or Page 3)
      return <ActiveLoggingScreen session={response.data} />;
    }
    ```
  * Shows the center illustration and the exact text: **`Add any workout to show your log`**.

---

## 11. User Progress & Analytics Screen (Wireframe Integration)

Powers the **📈 Progress** tab in the bottom navigation bar.

```mermaid
flowchart TD
    User["User Taps '📈 Progress'"] --> API["GET /api/progress/?period=1m"]
    API --> Res["200 OK Response"]
    Res --> TotalVol["Total Volume Lifted: 48,200 kg"]
    Res --> Chart["Interactive Area Chart: Apr 1 - Apr 18"]
    Res --> Grid["2x2 Metrics: Workouts (18), Avg Duration (46m), Total Sets (312), Best Streak (14d)"]
    Res --> Best["Your Best (1RM): Bench Press (102.5kg), Back Squat (135kg), Deadlift (160kg)"]
```

### 11.1 Get Progress Analytics
* **Method**: `GET`
* **URL**: `/api/progress/` *(or alias `/api/workout-sessions/progress/`)*
* **Query Parameters**:
  | Param | Type | Required | Values | Default | Description |
  | :--- | :--- | :---: | :--- | :--- | :--- |
  | `period` | string | Optional | `1w`, `1m`, `3m`, `all` | `1m` | Time range filter corresponding to the UI tabs `[All]`, `[1W]`, `[1M]`, `[3M]`. |
* **Headers**: `Authorization: Bearer <access_token>`

#### Wireframe UI Elements Mapping
| Wireframe UI Element | Backend Response Key | Example Value |
| :--- | :--- | :--- |
| Header Subtitle Date Range | `date_range_display` | `"Apr 1 - Apr 18, 2026"` |
| Active Filter Pill | `period` | `"1m"` |
| Total Volume Lifted Big Number | `total_volume_display` | `"48,200 kg"` |
| Total Volume Subtitle / Delta | `volume_subtitle` | `"↑ Total Volume Lifted"` |
| Volume Trend Direction | `volume_trend_direction` | `"up"` |
| Volume Percentage Delta | `volume_delta_display` | `"+12%"` |
| Volume Over Time Area Chart | `volume_chart` | `[{"date": "2026-04-01", "label": "Apr 1", "volume": 3012.5}, ...]` |
| Card 1: Workout Count | `metrics.workouts.display` | `"18"` |
| Card 1: Workout Subtitle | `metrics.workouts.subtitle` | `"↑ 3 seasons"` |
| Card 2: Avg Duration | `metrics.avg_duration.display` | `"46m"` |
| Card 2: Avg Duration Subtitle | `metrics.avg_duration.subtitle` | `"→ Stable"` |
| Card 3: Total Sets | `metrics.total_sets.display` | `"312"` |
| Card 3: Total Sets Subtitle | `metrics.total_sets.subtitle` | `"↑ 28 sets"` |
| Card 4: Best Streak | `metrics.best_streak.display` | `"14d"` |
| Card 4: Best Streak Subtitle | `metrics.best_streak.subtitle` | `"↑ New PR"` |
| "Your Best" List (PR / 1RM) | `personal_records` | Array of 1RM records (Bench Press, Squat, Deadlift) |
| PR Item Title | `personal_records[i].title` | `"Bench Press 1RM"` |
| PR Item Weight Display | `personal_records[i].weight_display` | `"102.5 kg"` |
| PR Item Date Display | `personal_records[i].date_display` | `"Apr 12 · barbell"` |
| PR Item Delta Badge | `personal_records[i].delta_display` | `"↑ +5kg"` |

#### Example Response `200 OK` (`?period=1m`)
```json
{
  "period": "1m",
  "date_range_display": "Apr 1 - Apr 18, 2026",
  "start_date": "2026-04-01",
  "end_date": "2026-04-18",
  "total_volume_lifted": 48200.0,
  "total_volume_display": "48,200 kg",
  "volume_unit": "kg",
  "volume_subtitle": "↑ Total Volume Lifted",
  "volume_trend_direction": "up",
  "volume_delta_display": "+12%",
  "volume_chart": [
    { "date": "2026-04-01", "label": "Apr 1", "volume": 3012.5 },
    { "date": "2026-04-04", "label": "Apr 4", "volume": 5422.5 },
    { "date": "2026-04-08", "label": "Apr 8", "volume": 8435.0 },
    { "date": "2026-04-12", "label": "Apr 12", "volume": 10845.0 },
    { "date": "2026-04-15", "label": "Apr 15", "volume": 9037.5 },
    { "date": "2026-04-18", "label": "Apr 18", "volume": 7230.0 }
  ],
  "metrics": {
    "workouts": {
      "value": 18,
      "display": "18",
      "subtitle": "↑ 3 seasons",
      "delta": "+3",
      "trend_direction": "up"
    },
    "avg_duration": {
      "value_minutes": 46,
      "display": "46m",
      "subtitle": "→ Stable",
      "trend_direction": "stable"
    },
    "total_sets": {
      "value": 312,
      "display": "312",
      "subtitle": "↑ 28 sets",
      "delta": "+28",
      "trend_direction": "up"
    },
    "best_streak": {
      "value_days": 14,
      "display": "14d",
      "subtitle": "↑ New PR",
      "trend_direction": "up"
    }
  },
  "personal_records": [
    {
      "id": 1,
      "title": "Bench Press 1RM",
      "exercise_name": "Bench Press 1RM",
      "weight_kg": "102.50",
      "weight_display": "102.5 kg",
      "reps": 1,
      "achieved_date": "2026-04-12",
      "date_display": "Apr 12 · barbell",
      "equipment": "barbell",
      "delta_display": "↑ +5kg",
      "icon": "bench_press"
    },
    {
      "id": 2,
      "title": "Back Squat 1RM",
      "exercise_name": "Back Squat 1RM",
      "weight_kg": "135.00",
      "weight_display": "135 kg",
      "reps": 1,
      "achieved_date": "2026-04-08",
      "date_display": "Apr 8",
      "equipment": "barbell",
      "delta_display": "↑ +7.5kg",
      "icon": "squat"
    },
    {
      "id": 3,
      "title": "Deadlift 1RM",
      "exercise_name": "Deadlift 1RM",
      "weight_kg": "160.00",
      "weight_display": "160 kg",
      "reps": 1,
      "achieved_date": "2026-04-03",
      "date_display": "Apr 3 · barbell",
      "equipment": "barbell",
      "delta_display": "↑ +10kg",
      "icon": "deadlift"
    }
  ]
}
```

---

## 12. Legacy Workout & Cardio Logs

Supported for backward compatibility with existing mobile clients.

### 10.1 Workout Logs
- **GET** `/api/logs/workout/`: User's workout logs.
- **POST** `/api/logs/workout/`:
```json
{
  "workout": 1,
  "date": "2026-09-20",
  "duration_minutes": 45,
  "calories_burned": 280,
  "notes": "Great morning session"
}
```

### 10.2 Cardio Logs
- **GET** `/api/logs/cardio/`: User's cardio logs.
- **POST** `/api/logs/cardio/`:
```json
{
  "workout": 1,
  "date": "2026-09-20",
  "duration_minutes": 30,
  "distance_km": 5.0,
  "calories_burned": 310
}
```

---

## 13. Stripe Subscriptions & In-App Purchases

Handles mobile user subscription plans, checkout sessions, mobile payment sheets, and Stripe webhooks.

```mermaid
sequenceDiagram
    actor App as Mobile App
    participant Backend as Django Backend
    participant Stripe as Stripe API
    participant DB as Database

    Note over App,Backend: 1. Fetch Available Plans
    App->>Backend: GET /api/subscriptions/plans/
    Backend-->>App: List of active plans (Pro, VIP)

    Note over App,Backend: 2. Initiate Checkout
    App->>Backend: POST /api/subscriptions/checkout/ {"plan_id": 1, "billing_cycle": "monthly"}
    Backend->>Stripe: Create Customer & Checkout Session
    Stripe-->>Backend: Checkout Session (URL & ID)
    Backend-->>App: {"checkout_url": "...", "session_id": "..."}

    Note over App,Stripe: 3. User Completes Payment
    App->>Stripe: Complete Card Payment
    Stripe->>Backend: POST /api/subscriptions/webhook/ [checkout.session.completed]
    Backend->>DB: Update/Create UserSubscription (status="active", current_period_end)
    Backend-->>Stripe: 200 OK

    Note over App,Backend: 4. Check Status
    App->>Backend: GET /api/subscriptions/my-subscription/
    Backend-->>App: {"has_subscription": true, "status": "active", "is_valid": true}
```

### 13.1 List Active Subscription Plans
* **Method**: `GET`
* **URL**: `/api/subscriptions/plans/`
* **Access**: Public / Authenticated
* **Response `200 OK`**:
```json
[
  {
    "id": 1,
    "title": "HYKX",
    "tier_badge": "Pro",
    "cta_label": "Subscribe to Yearly plan",
    "subtitle": "Get full access to HYKX",
    "benefits": [
      "Unlimited Routines",
      "100+ machines",
      "Details instruction, tips",
      "Advanced progress tracking",
      "Advanced analytics"
    ],
    "monthly_price": "4.99",
    "monthly_billing_note": "Billed monthly",
    "monthly_save_badge": "Save 10%",
    "yearly_price": "24.99",
    "yearly_cadence_label": "Yearly",
    "yearly_billing_note": "Billed Yearly",
    "yearly_save_badge": "Save 35%",
    "currency": "eur",
    "currency_symbol": "€",
    "is_active": true
  }
]
```

### 13.2 Check User Subscription Status
* **Method**: `GET`
* **URL**: `/api/subscriptions/my-subscription/`
* **Headers**: `Authorization: Bearer <access_token>`
* **Response `200 OK` (Active Subscriber)**:
```json
{
  "has_subscription": true,
  "status": "active",
  "is_valid": true,
  "message": "Active subscription found.",
  "subscription": {
    "id": 1,
    "status": "active",
    "billing_cycle": "yearly",
    "plan": 1,
    "plan_title": "HYKX",
    "plan_tier": "Pro",
    "plan_benefits": [
      "Unlimited Routines",
      "100+ machines",
      "Details instruction, tips",
      "Advanced progress tracking",
      "Advanced analytics"
    ],
    "is_valid": true,
    "started_at": "2026-09-28T14:30:00Z",
    "current_period_end": "2027-09-28T14:30:00Z",
    "cancel_at_period_end": false,
    "canceled_at": null,
    "created_at": "2026-09-28T14:30:00Z"
  }
}
```
* **Response `200 OK` (Free / Unsubscribed User)**:
```json
{
  "has_subscription": false,
  "status": "none",
  "is_valid": false,
  "message": "No active subscription found.",
  "subscription": null
}
```

### 13.3 Native In-App Card Subscription (Figma Screen 5: "Add Card")
Used when the user enters credit/debit card details directly inside the app on Screen 5.
The mobile app creates a `payment_method_id` using the Stripe Mobile SDK (`stripe.createPaymentMethod`) and sends it to the backend.

* **Method**: `POST`
* **URL**:
  - `/api/subscriptions/subscribe/` (Primary)
  - `/api/subscriptions/card-payment/` (Alias)
* **Headers**: `Authorization: Bearer <access_token>`, `Content-Type: application/json`
* **Request**:
```json
{
  "plan_id": 1,
  "billing_cycle": "yearly",
  "payment_method_id": "pm_card_visa",
  "save_card": true
}
```
* **Response `200 OK` (Subscription Activated)**:
```json
{
  "success": true,
  "status": "active",
  "requires_action": false,
  "client_secret": null,
  "message": "Subscription activated successfully!",
  "subscription": {
    "id": 1,
    "status": "active",
    "billing_cycle": "yearly",
    "plan": 1,
    "plan_title": "HYKX",
    "plan_tier": "Pro",
    "plan_benefits": [
      "Unlimited Routines",
      "100+ machines",
      "Details instruction, tips",
      "Advanced progress tracking",
      "Advanced analytics"
    ],
    "is_valid": true,
    "started_at": "2026-09-28T14:30:00Z",
    "current_period_end": "2027-09-28T14:30:00Z",
    "cancel_at_period_end": false,
    "canceled_at": null,
    "created_at": "2026-09-28T14:30:00Z"
  }
}
```
* **Response `200 OK` (3D Secure / Bank Authentication Required)**:
```json
{
  "success": true,
  "status": "incomplete",
  "requires_action": true,
  "client_secret": "pi_xxx_secret_xxx",
  "message": "Card authentication required.",
  "subscription": { ... }
}
```

### 13.4 Create Checkout Session / Mobile Payment Sheet
* **Method**: `POST`
* **URL**: `/api/subscriptions/checkout/`
* **Headers**: `Authorization: Bearer <access_token>`
* **Web / Redirect Mode Request**:
```json
{
  "plan_id": 1,
  "billing_cycle": "yearly",
  "success_url": "https://myapp.com/subscription/success?session_id={CHECKOUT_SESSION_ID}",
  "cancel_url": "https://myapp.com/subscription/cancel"
}
```
* **Mobile In-App PaymentSheet Mode Request**:
```json
{
  "plan_id": 1,
  "billing_cycle": "yearly",
  "payment_sheet": true
}
```
* **Mobile PaymentSheet Response `200 OK`**:
```json
{
  "paymentIntent": "pi_test_secret_...",
  "ephemeralKey": "ek_test_secret_...",
  "customer": "cus_test_...",
  "publishableKey": "pk_test_..."
}
```

### 13.5 Cancel Subscription
* **Method**: `POST`
* **URL**: `/api/subscriptions/cancel/`
* **Headers**: `Authorization: Bearer <access_token>`
* **Response `200 OK`**:
```json
{
  "detail": "Subscription scheduled to cancel at end of billing period.",
  "status": "active",
  "cancel_at_period_end": true,
  "current_period_end": "2027-09-28T14:30:00Z"
}
```

### 13.6 Stripe Webhook Receiver
* **Method**: `POST`
* **URL**: `/api/subscriptions/webhook/`
* **Headers**: `Stripe-Signature: <sig_header>`
* **Events Handled**:
  - `checkout.session.completed`: Activates user's subscription from web redirect checkout.
  - `payment_intent.succeeded`: Activates user's subscription from mobile in-app payments.
  - `invoice.payment_succeeded`: Advances `current_period_end` date on successful monthly/yearly renewals.
  - `customer.subscription.updated`: Syncs status and cancellation flags.
  - `customer.subscription.deleted`: Marks status as `canceled` and records expiration.

---

## 14. Admin Panel & Operations

Access restricted to staff/admin users (`is_staff=True`).

| Endpoint | Method | Description |
|---|---|---|
| `/api/admin-panel/dashboard/` | `GET` | High-level metrics: total users, active workouts, scans |
| `/api/admin-panel/users/` | `GET` | User management & profile list |
| `/api/admin-panel/equipment/` | `GET`, `POST` | Equipment administration |
| `/api/admin-panel/workouts/` | `GET`, `POST` | Workout administration |
| `/api/admin-panel/scans/volume/` | `GET` | Daily/weekly AI scan volume analytics |
| `/api/admin-panel/scans/logs/` | `GET` | Audit log of all AI equipment scans |
| `/api/admin-panel/support/` | `GET`, `POST` | Support ticket queue |
| `/api/admin-panel/subscriptions/` | `GET`, `POST` | User subscription plans & management |
| `/api/admin-panel/settings/` | `GET`, `PATCH` | Global app configuration |
| `/api/admin-panel/team/` | `GET`, `POST` | Admin staff access management |

---

## Postman Testing Quick Checklist

1. **Check System Health**:  
   `GET http://localhost:9003/api/health/` -> Status should be `"ok"` and `api_key: "configured"`.
2. **Authenticate**:  
   `POST http://localhost:9003/api/auth/login/` with seeded credentials (`user@gmail.com` / `password123` or your created user). Save `access` token.
3. **Scan Equipment**:  
   `POST http://localhost:9003/api/equipment-scans/` with `image` file -> inspect `scan_id`, `match`, `recommended_exercises`.
4. **Start Workout Session**:  
   `POST http://localhost:9003/api/workout-sessions/start/` -> returns active session `id`.
5. **Log Set**:  
   `POST http://localhost:9003/api/workout-sessions/<id>/sets/` with reps & weight.
6. **Finish Workout**:  
   `POST http://localhost:9003/api/workout-sessions/<id>/finish/` -> check calculated `calories_burned` and `duration_seconds`.
7. **Verify Dashboard Streak**:  
   `GET http://localhost:9003/api/dashboard/` -> verify updated streak count.
