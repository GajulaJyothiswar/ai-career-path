# Database ER Diagram

This diagram reflects the main SQLAlchemy models and relationships in `backend/app/models/`.

```mermaid
erDiagram
    USERS ||--o| STUDENT_PROFILES : has
    USERS ||--o| COUNSELLOR_PROFILES : has
    USERS ||--o{ EMAIL_VERIFICATION_OTPS : has
    USERS ||--o{ PASSWORD_RESET_TOKENS : has
    USERS ||--o{ ACTIVITY_LOGS : creates

    STUDENT_PROFILES ||--o{ STUDENT_SKILLS : has
    SKILLS ||--o{ STUDENT_SKILLS : referenced_by
    STUDENT_PROFILES }o--o{ INTERESTS : student_interests
    STUDENT_PROFILES }o--o{ STRENGTHS : student_strengths

    EDUCATION_PATHWAYS ||--o{ CAREERS : contains
    EDUCATION_PATHWAYS ||--o{ COURSES : offers
    CAREERS ||--o{ COURSES : relates
    CAREERS ||--o{ CAREER_REQUIRED_SKILLS : requires
    SKILLS ||--o{ CAREER_REQUIRED_SKILLS : required_in
    CAREERS ||--o{ CAREER_OPPORTUNITIES : has
    CAREERS ||--o{ LEARNING_RESOURCES : has
    SKILLS ||--o{ LEARNING_RESOURCES : supports
    CAREERS }o--o{ INTERESTS : career_interests
    CAREERS }o--o{ STRENGTHS : career_strengths

    STUDENT_PROFILES ||--o{ RECOMMENDATIONS : receives
    CAREERS ||--o{ RECOMMENDATIONS : recommended
    DATASET_VERSIONS ||--o{ RECOMMENDATIONS : tracks

    STUDENT_PROFILES ||--o{ SKILL_GAP_REPORTS : has
    CAREERS ||--o{ SKILL_GAP_REPORTS : analyzed_for

    STUDENT_PROFILES ||--o{ LEARNING_ROADMAPS : has
    CAREERS ||--o{ LEARNING_ROADMAPS : targets
    COUNSELLOR_PROFILES ||--o{ LEARNING_ROADMAPS : reviews
    LEARNING_ROADMAPS ||--o{ ROADMAP_TASKS : contains
    SKILLS ||--o{ ROADMAP_TASKS : task_skill
    LEARNING_RESOURCES ||--o{ ROADMAP_TASKS : task_resource

    STUDENT_PROFILES ||--o{ GUIDANCE_NOTES : receives
    COUNSELLOR_PROFILES ||--o{ GUIDANCE_NOTES : writes
    LEARNING_ROADMAPS ||--o{ GUIDANCE_NOTES : related_to

    STUDENT_PROFILES ||--o{ STUDENT_FEEDBACK : gives
    RECOMMENDATIONS ||--o{ STUDENT_FEEDBACK : feedback_for
    CAREERS ||--o{ STUDENT_FEEDBACK : feedback_career

    STUDENT_PROFILES ||--o{ STUDENT_COUNSELLOR_ASSIGNMENTS : assigned
    COUNSELLOR_PROFILES ||--o{ STUDENT_COUNSELLOR_ASSIGNMENTS : assigned
    USERS ||--o{ STUDENT_COUNSELLOR_ASSIGNMENTS : assigned_by

    RATE_LIMIT_COUNTERS {
      int id PK
      string bucket
      datetime window_start
      int count
    }

    USERS {
      int id PK
      string full_name
      string email UK
      string password_hash
      string role
      bool is_email_verified
      bool is_active
      bool consent_data_collection
      int session_version
    }

    STUDENT_PROFILES {
      int id PK
      int user_id FK
      int age
      string state
      decimal tenth_percentage
      string education_board
      string learning_preference
      bool onboarding_completed
      int profile_completion
    }

    COUNSELLOR_PROFILES {
      int id PK
      int user_id FK
      string specialization
      bool is_active
    }

    CAREERS {
      int id PK
      string name
      string slug UK
      string category
      int education_pathway_id FK
      string verification_status
      bool is_active
    }

    SKILLS {
      int id PK
      string name UK
      string category
    }

    RECOMMENDATIONS {
      int id PK
      int student_profile_id FK
      int career_id FK
      int dataset_version_id FK
      float compatibility_score
      float rule_score
      float ml_score
      float ml_probability
      bool is_saved
    }

    SKILL_GAP_REPORTS {
      int id PK
      int student_profile_id FK
      int career_id FK
      float coverage_score
      json matching_skills
      json missing_skills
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
      int skill_id FK
      int resource_id FK
      string status
      string priority
    }

    GUIDANCE_NOTES {
      int id PK
      int counsellor_profile_id FK
      int student_profile_id FK
      int roadmap_id FK
      text note
      int version
    }
```

## Key Integrity Rules

- Foreign keys are enforced in SQLite app connections.
- User roles constrained to `student|admin|counsellor`.
- Recommendation `compatibility_score` constrained to 0-100.
- Feedback rating constrained to 1-5 when present.
- Roadmap task status/priority constrained by check constraints.
- Unique constraints include: user email, career slug, skill name, student-counsellor assignment pair, student-career roadmap pair, student-skill pair, career-skill pair.
- Deleting a user cascades profile-owned data; activity logs retain with `user_id=NULL` (anonymized audit trail).
