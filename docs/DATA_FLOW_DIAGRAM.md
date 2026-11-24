# Data flow diagram

## Context diagram (level 0)

```mermaid
flowchart LR
    Student([Student / Visitor])
    Admin([Admin])
    Counsellor([Counsellor])
    System["PathFinderAI\nReact SPA + Flask API"]
    DB[("SQLite\ndemo database")]
    ML[("Calibrated classifier\n+ evaluation metadata")]
    Mail[("SMTP / development console\nOTP and reset token")]

    Student -->|registration, questionnaire, career choice, feedback| System
    System -->|career catalogue, explanations, gap charts, roadmap, notes| Student
    Admin -->|account/assignment/catalogue commands| System
    System -->|dashboard, activity, options| Admin
    Counsellor -->|assignment-scoped review, notes| System
    System -->|assigned student data| Counsellor
    System <-->|ORM reads/writes| DB
    System -->|profile vector| ML
    ML -->|calibrated probabilities| System
    System -->|OTP / token delivery in dev or SMTP| Mail
```

## Level 1: main processes and stores

```mermaid
flowchart TB
    subgraph Sources
        U["User input\nregistration / questionnaire / UI actions"]
    end

    P1["1. Auth & session\nvalidate, hash, verify, rate-limit"]
    D1[("D1 Users & tokens\nusers, OTPs, reset tokens,\nrate-limit counters")]
    P2["2. Profile service\nvalidate + persist questionnaire"]
    D2[("D2 Profiles & catalogue\nstudent_profiles, interests,\nstrengths, skills, careers")]
    P3["3. Recommendation engine\nrule score + ML probability"]
    D3[("D3 ML artefact\njoblib + evaluation.json")]
    D4[("D4 Recommendations\nscores, reasons, alternatives")]
    P4["4. Skill-gap service\nweighted coverage + priorities"]
    D5[("D5 Skill-gap reports")]
    P5["5. Roadmap service\nstaged tasks + resources"]
    D6[("D6 Roadmaps & tasks")]
    P6["6. Admin / counsellor service\nCRUD, assignments, notes"]
    D7[("D7 Assignments, notes,\nactivity logs")]

    U --> P1 --> D1
    P1 --> P2 --> D2
    P2 --> P3
    D2 --> P3
    D3 --> P3 --> D4
    D4 --> P5
    D2 --> P4 --> D5
    D5 --> P5 --> D6
    D2 --> P6
    D4 --> P6
    D6 --> P6
    P6 --> D7
    P6 --> D2
```

## Detailed flows

### A. Registration and questionnaire

1. Browser posts registration data to `/api/auth/register`.
2. Auth service normalises the email, validates the password, hashes it with PBKDF2-SHA256, creates an OTP hash and a student user.
3. OTP is delivered by SMTP or, only in development, printed/returned as `dev_otp`.
4. `/api/auth/verify-email` compares hashes, enforces expiry/attempt limits and marks the account verified.
5. Login creates an httpOnly session cookie and mirrors the CSRF token for the SPA.
6. `/api/student/questionnaire` validates and stores the six questionnaire sections in `student_profiles`, association tables and `student_skills`.

### B. Recommendation generation

1. Browser posts `/api/recommendations/generate` with the CSRF header.
2. Profile service serialises the student profile; shared feature encoding produces one sparse vector.
3. Rule engine compares interests, strengths, skills, percentage, learning preference and broad state applicability with each active career.
4. `predict_probabilities()` loads the calibrated artefact and returns one probability per career slug. If the artefact or usable output is absent, the engine explicitly records `rules-only-v1`.
5. The engine blends `0.65 x rule_score + 0.35 x (probability x 100)` when a usable probability exists, stores reasons and alternatives, and returns the ranked list.
6. Stored reasons are plain text derived from the actual matched fields and the actual probability — no fixed recommendation list is used.

### C. Skill gap and roadmap

1. `/api/skill-gap/generate` compares self-reported skills with `career_required_skills`.
2. Coverage is `matched_weight / total_weight`, where `core=3`, `important=2`, `helpful=1`; missing skills become prioritised tasks.
3. `/api/roadmaps/generate` creates one roadmap per `(student, career)` and stages tasks: eligibility verification, core skills, important skills, helpful skills, practice and mentor review.
4. Regeneration returns the existing roadmap unchanged; task status and counsellor notes are preserved.

### D. Admin and counsellor

1. Admin writes catalogue records through validated services; verification requires a source reference and careers with student history cannot be hard-deleted.
2. Admin assignments create active links in `student_counsellor_assignments`.
3. Counsellor requests are checked against the assignment on every read/write.
4. Guidance note updates require `expected_version`; a conditional SQL `UPDATE`/`DELETE` increments `version` or returns HTTP 409 on conflict.
5. Task-level notes are stored on `roadmap_tasks.counsellor_notes` and rendered on the student roadmap page.

## Trust boundary note

Only the browser is untrusted. All role checks, validation, rate limits, session checks and CSRF enforcement happen in the Flask API; frontend validation is a usability aid, not a security boundary.
