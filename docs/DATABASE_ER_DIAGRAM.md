# Database entity-relationship diagram

The application uses SQLite through SQLAlchemy. The diagram shows the 25 ORM entities plus the four many-to-many association tables. Foreign keys are enforced on every application connection.

```mermaid
erDiagram
    USERS ||--o| STUDENT_PROFILES : "has"
    USERS ||--o| COUNSELLOR_PROFILES : "has"
    USERS ||--o{ EMAIL_VERIFICATION_OTPS : "owns"
    USERS ||--o{ PASSWORD_RESET_TOKENS : "owns"
    USERS ||--o{ ACTIVITY_LOGS : "audits (SET NULL on delete)"

    STUDENT_PROFILES ||--o{ STUDENT_SKILLS : "reports"
    STUDENT_PROFILES ||--o{ RECOMMENDATIONS : "receives"
    STUDENT_PROFILES ||--o{ SKILL_GAP_REPORTS : "receives"
    STUDENT_PROFILES ||--o{ LEARNING_ROADMAPS : "owns"
    STUDENT_PROFILES ||--o{ GUIDANCE_NOTES : "receives"
    STUDENT_PROFILES ||--o{ STUDENT_FEEDBACK : "gives"
    STUDENT_PROFILES ||--o{ STUDENT_COUNSELLOR_ASSIGNMENTS : "assigned in"

    COUNSELLOR_PROFILES ||--o{ STUDENT_COUNSELLOR_ASSIGNMENTS : "assigned to"
    COUNSELLOR_PROFILES ||--o{ GUIDANCE_NOTES : "writes"
    COUNSELLOR_PROFILES ||--o{ LEARNING_ROADMAPS : "reviews"

    EDUCATION_PATHWAYS ||--o{ CAREERS : "groups"
    EDUCATION_PATHWAYS ||--o{ COURSES : "groups"
    CAREERS ||--o{ COURSES : "suggests"
    CAREERS ||--o{ CAREER_REQUIRED_SKILLS : "requires"
    CAREERS ||--o{ CAREER_OPPORTUNITIES : "lists"
    SKILLS ||--o{ CAREER_REQUIRED_SKILLS : "required by"
    SKILLS ||--o{ STUDENT_SKILLS : "reported as"
    SKILLS ||--o{ ROADMAP_TASKS : "linked to"

    CAREERS ||--o{ RECOMMENDATIONS : "recommended in"
    CAREERS ||--o{ SKILL_GAP_REPORTS : "analysed in"
    CAREERS ||--o{ LEARNING_ROADMAPS : "planned in"
    CAREERS ||--o{ STUDENT_FEEDBACK : "feedback about"
    DATASET_VERSIONS ||--o{ RECOMMENDATIONS : "scores lineage (SET NULL)"
    LEARNING_ROADMAPS ||--o{ ROADMAP_TASKS : "contains"
    LEARNING_ROADMAPS ||--o{ GUIDANCE_NOTES : "context for (SET NULL)"
    RECOMMENDATIONS ||--o{ STUDENT_FEEDBACK : "feedback about (SET NULL)"
    LEARNING_RESOURCES ||--o{ ROADMAP_TASKS : "linked to (SET NULL)"

    STUDENT_PROFILES }o--o{ INTERESTS : student_interests
    STUDENT_PROFILES }o--o{ STRENGTHS : student_strengths
    CAREERS }o--o{ INTERESTS : career_interests
    CAREERS }o--o{ STRENGTHS : career_strengths

    USERS {
        int id PK
        string email UK
        string role "student|admin|counsellor"
        bool is_email_verified
        bool is_active
        bool consent_data_collection
        int session_version
    }
    STUDENT_PROFILES {
        int id PK
        int user_id FK
        float tenth_percentage
        string state
        string learning_preference
        bool onboarding_completed
    }
    COUNSELLOR_PROFILES {
        int id PK
        int user_id FK
        string specialization
        bool is_active
    }
    STUDENT_COUNSELLOR_ASSIGNMENTS {
        int id PK
        int student_profile_id FK
        int counsellor_profile_id FK
        int assigned_by_user_id FK
        bool is_active
    }
    INTERESTS {
        int id PK
        string name UK
    }
    STRENGTHS {
        int id PK
        string name UK
    }
    EDUCATION_PATHWAYS {
        int id PK
        string name UK
        string category
    }
    CAREERS {
        int id PK
        string slug UK
        string name UK
        int education_pathway_id FK
        string verification_status
    }
    COURSES {
        int id PK
        string name
        int career_id FK
        int education_pathway_id FK
    }
    SKILLS {
        int id PK
        string name UK
    }
    STUDENT_SKILLS {
        int id PK
        int student_profile_id FK
        int skill_id FK
        string proficiency
    }
    CAREER_REQUIRED_SKILLS {
        int id PK
        int career_id FK
        int skill_id FK
        string importance "core|important|helpful"
        int priority
    }
    CAREER_OPPORTUNITIES {
        int id PK
        int career_id FK
        string title
    }
    LEARNING_RESOURCES {
        int id PK
        string title
        string url
    }
    RECOMMENDATIONS {
        int id PK
        int student_profile_id FK
        int career_id FK
        int dataset_version_id FK
        float compatibility_score
        float rule_score
        float ml_probability
        json match_reasons
        string model_version
    }
    SKILL_GAP_REPORTS {
        int id PK
        int student_profile_id FK
        int career_id FK
        float coverage_score
        json priorities
    }
    STUDENT_FEEDBACK {
        int id PK
        int student_profile_id FK
        int recommendation_id FK
        int career_id FK
        bool consent_given
    }
    DATASET_VERSIONS {
        int id PK
        string version UK
        int sample_count
        bool is_active
    }
    LEARNING_ROADMAPS {
        int id PK
        int student_profile_id FK
        int career_id FK
        int counsellor_profile_id FK
        string status
    }
    ROADMAP_TASKS {
        int id PK
        int roadmap_id FK
        int stage
        int order_index
        string status
        string counsellor_notes
    }
    GUIDANCE_NOTES {
        int id PK
        int counsellor_profile_id FK
        int student_profile_id FK
        int roadmap_id FK
        int version
    }
    EMAIL_VERIFICATION_OTPS {
        int id PK
        int user_id FK
        string otp_hash
        datetime expires_at
    }
    PASSWORD_RESET_TOKENS {
        int id PK
        int user_id FK
        string token_hash
        datetime expires_at
    }
    RATE_LIMIT_COUNTERS {
        int id PK
        string bucket
        datetime window_start
        int count
    }
    ACTIVITY_LOGS {
        int id PK
        int user_id FK
        string action
        json details
    }
```

## Relationship and constraint notes

- `users -> student_profiles` and `users -> counsellor_profiles` are one-to-one; both cascade on delete.
- `student_counsellor_assignments` is the many-to-many link between students and counsellors, with `assigned_by_user_id` set to `NULL` if the assigning admin is deleted.
- Interests and strengths are shared reference lists joined through four association tables. Deleting either side removes the link, not the reference record.
- `career_required_skills` stores the importance (`core`, `important`, `helpful`) and ordering used by both skill-gap weighting and rule scoring.
- A roadmap is unique per `(student_profile_id, career_id)`; regeneration returns the existing roadmap so task progress is preserved.
- `guidance_notes.version` implements optimistic concurrency. A stale `expected_version` returns HTTP 409 instead of overwriting a newer note.
- `student_feedback.consent_given` is per submission and is the authoritative consent record.
- `activity_logs.user_id` uses `ON DELETE SET NULL`, so audit history is retained without personal linkage after account deletion.
- Reset tokens and OTPs store only hashes; the plaintext value is never persisted.
- Rate-limit counters are keyed by `(bucket, window_start)` and old windows are cleaned periodically.

## Migration chain

```text
2d2837326b6a (initial schema)
  -> 974bb633b3b1 (strengths)
  -> b8f1c2d3a4e5 (session versions, rate-limit counters)
  -> 9c4d7e2a1f60 (guidance-note versions, consent cleanup)  [head]
```

Check with:

```powershell
cd backend
python -m flask --app wsgi.py db heads
```
