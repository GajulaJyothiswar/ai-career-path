# Phase 5 Completion Report — Career Guidance, Explainability and Student Experience

**Branch:** `phase/5-career-guidance-ai-ml`  
**Base commit:** `ba56016`  
**Database used for all runtime validation:** PostgreSQL `pathfinder_staging` only  
**Production cutover/public deployment:** not performed and not authorised  
**Linux runtime verification:** still pending an actual Linux runner  
**Commit message:** `feat(phase5): add explainable guidance and optional assessment fields`

## 1. Scope delivered

Phase 5 extends the working guidance experience additively. Existing rule/hybrid recommendation logic, calibrated-model artifacts, tenant isolation, consent gates, assignment checks and ownership checks were preserved.

- The questionnaire now accepts optional `preferred_subjects`, `preferred_stream`, `career_goals`, `marksheet_upload_consent` and `marksheet_note` fields. Class 10 percentage remains the only required finalisation field.
- Marksheet handling is an explicit boolean preference plus an optional note. No file upload, storage, OCR or parsing was added.
- Curated-option validation, explicit boolean validation, text-length limits and percentage-only finalisation were added to the assessment path.
- Recommendation records now store `score_breakdown` and `explanation_inputs`. Rule components are traceable, and the optional academic-context component is capped at 5 points.
- A limited-data path explicitly explains when few optional signals were supplied and does not imply that a trained model produced those recommendations.
- Skill-gap results now include `why_needed`, suggested proficiency levels (`core = advanced`, `important = intermediate`, `helpful = beginner`) and `next_step` guidance.
- Roadmap tasks now carry explicit `task_kind` values (`milestone`, `practice`, `project`, `resource`, `review`) and more explanatory descriptions. Existing idempotent regeneration and completed-task preservation remain intact.
- Catalogue pathways, careers, courses and learning resources now accept `source_name`, `source_url`, `last_verified_date` and `applicable_conditions`. Student-facing labels are derived from explicit verification status and explicit verification dates only; `last_updated` is not treated as verification evidence.
- Admin catalogue forms expose the new source fields. Admin-only mutation checks and activity logging were retained and exercised.
- Student-facing questionnaire, dashboard, recommendations, skill-gap, roadmap and catalogue screens were updated. Pure frontend guidance helpers and their tests were added.
- No ML model was retrained and no model metric was fabricated, changed or newly claimed as real-world evidence.

## 2. Data model and migration

One additive Alembic revision was created and applied to `pathfinder_staging`:

| Revision | Purpose |
| --- | --- |
| `a6b7c8d9e0f1` | Adds optional assessment columns, recommendation explanation JSON columns, a constrained `task_kind` column and catalogue source metadata columns. Every column is nullable or defaulted; existing rows remain valid. |

Staging migration state was checked before and after the upgrade:

- Before: `f5b2c3d4e5f6`
- Head: `a6b7c8d9e0f1`
- After upgrade: `a6b7c8d9e0f1 (head)`

Pre-Phase-5 rollback evidence:

- Manifest: `C:\Users\gajul\AppData\Local\Temp\opencode\phase5_backups\20261124T162124Z\manifest.json`
- Staging dump SHA-256: `31B016FE157A870FA3F8CEB5351C781023A4FA4E208E2E26D8199B77083EEFFB`
- Original SQLite SHA-256 before and after Phase 5: `66DA735A29E85BF247940670B89F93416B65EDD16D051CAE78400400A2707D37` (unchanged)

## 3. Preservation of prior security and product behaviour

- Active institution still comes only from the signed session and is revalidated against membership, account status and institution verification. Client tenant headers and body IDs are not trusted.
- Global `users`, separate `institutions`/`institution_memberships`, and student-owned data ownership remain unchanged. No permanent institution identifier was added to `users` or `student_profiles`.
- RLS and `FORCE ROW LEVEL SECURITY` remain enabled on the protected tables. The non-superuser `pathfinder_app` role and transaction-local GUCs were used by the PostgreSQL security harness.
- RBAC/ABAC, consent gates, assignment checks and ownership checks were not relaxed. A student attempting to edit catalogue metadata received `403`, and the denied value was verified not to persist.
- Controlled transfer/exit, invitation, consent and privacy-request behaviour from Phases 3 and 4 was re-exercised by the staging workflow and RLS/security harness.
- Existing ML evidence in `backend/app/ml/models/evaluation.json` was left unchanged. Its recorded figures come from 630 synthetic rows, 21 classes and 61 features and are explicitly not real-world validation. No new accuracy claim was made.

## 4. Verification evidence

Evidence directory: `C:\Users\gajul\AppData\Local\Temp\opencode\phase5_evidence`

All commands were run locally against `pathfinder_staging` with `FLASK_ENV=staging` and an explicit staging-only `DATABASE_URL`; no production resource was contacted.

| Check | Command | Result |
| --- | --- | --- |
| Python syntax | `python -m compileall -q app scripts` | passed |
| Phase 5 backend tests | `python -m pytest app/tests/test_phase5_guidance.py -q` | 6 passed |
| Full backend suite | `python -m pytest app/tests -q` | 128 passed, 0 failures |
| Frontend tests | `npm test` | 25 passed, 6 files |
| Frontend production build | `npm run build` | succeeded |
| Staging workflow | `python -m scripts.staging_verify --output ...\staging_workflow.json` | 115 checks, 0 failures |
| PostgreSQL RLS/security | `python -m scripts.phase3_staging_security --output ...\rls_security.json` | 34 passed, 0 failures |
| Staging Alembic head | `python -m flask --app app db current` | `a6b7c8d9e0f1 (head)` |
| SQLite preservation | `Get-FileHash -Algorithm SHA256` | unchanged |

Evidence files:

- `phase5_evidence/staging_workflow.json` — 115 checks, all passed.
- `phase5_evidence/rls_security.json` — 34 checks, all passed.
- `phase5_evidence/rollback_sql.txt` — generated offline downgrade SQL from `a6b7c8d9e0f1` to `f5b2c3d4e5f6`; not executed against staging.

A first staging workflow run failed only `phase5: limited-data reason stored` and `phase5: limited-data explanation inputs stored`. The migrated fixture retained earlier interests, strengths and skills, so the minimal questionnaire payload had not actually been minimal. The staging payload was corrected to clear those rich fields explicitly, and the rerun passed 115/115. This is recorded here rather than being hidden or treated as a product failure.

## 5. Known limitations

- Linux runtime verification remains pending. No actual Linux runner, SSH target or CI job was available; no claim is made about Linux behaviour.
- No production database, production configuration, public deployment, infrastructure purchase or paid external LLM API was used.
- No Git remote is configured. The commit is local only and was not pushed.
- No real student data was used. Staging accounts and catalogue records are synthetic fixtures.
- A dedicated accessibility audit remains Phase 6 work. Responsive layout and labelled/hinted controls were preserved and extended, but no formal audit claim is made.
- One unused `RoleHome.jsx` placeholder remains outside the active router; no active workflow uses a fake button or placeholder page.
- Source freshness reflects only an admin-supplied `last_verified_date`. No external source was contacted to confirm the sample staging source URLs.
- Catalogue records remain indicative unless an authorised admin explicitly verifies them; no admission cutoffs, eligibility rules or dates were invented.

## 6. Rollback procedure

1. Restore the pre-Phase-5 staging dump from the manifest above, or recreate staging from that dump.
2. Downgrade the applied revision. The static SQL was reviewed offline with:

   ```powershell
   python -m flask --app app db downgrade a6b7c8d9e0f1:f5b2c3d4e5f6 --sql
   ```

   To actually downgrade staging, run the matching command without `--sql` while the staging environment variables are set.
3. Revert the local Phase 5 commit to remove the model, service, API, frontend, test and migration changes.
4. Confirm staging head is `f5b2c3d4e5f6`.
5. Rerun `python -m scripts.staging_verify` and `python -m scripts.phase3_staging_security` against `pathfinder_staging`.
6. Do not touch the original SQLite database or any production resource.
