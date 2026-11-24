# Use-case diagram

```mermaid
flowchart LR
    Student([Student])
    Admin([Admin])
    Counsellor([Career Counsellor])
    Public([Visitor])

    subgraph PublicUC["Public use cases"]
        UC1["Register student account"]
        UC2["Verify email / resend OTP"]
        UC3["Login / logout"]
        UC4["Forgot / reset password"]
        UC5["Browse indicative career catalogue"]
    end

    subgraph StudentUC["Student use cases"]
        S1["Complete six-step questionnaire"]
        S2["View and update profile"]
        S3["Generate explained recommendations"]
        S4["Save recommendations and give consented feedback"]
        S5["Analyse weighted skill gap"]
        S6["Generate and track staged roadmap"]
        S7["Delete own account with password confirmation"]
    end

    subgraph AdminUC["Admin use cases"]
        A1["Review dashboard and activity"]
        A2["Enable/disable accounts"]
        A3["Create counsellor accounts"]
        A4["Assign / unassign counsellors to students"]
        A5["Manage catalogue\npathways, careers, courses, skills, resources"]
        A6["Mark records verified with a source reference"]
    end

    subgraph CounsellorUC["Counsellor use cases"]
        C1["View only assigned students"]
        C2["Review profile, recommendations and skill gaps"]
        C3["Write versioned guidance notes"]
        C4["Review roadmap and leave task-level notes"]
    end

    Public --> UC1
    Public --> UC2
    Public --> UC3
    Public --> UC4
    Public --> UC5

    Student --> UC3
    Student --> UC4
    Student --> S1
    Student --> S2
    Student --> S3
    Student --> S4
    Student --> S5
    Student --> S6
    Student --> S7
    Student --> UC5

    Admin --> UC3
    Admin --> A1
    Admin --> A2
    Admin --> A3
    Admin --> A4
    Admin --> A5
    Admin --> A6

    Counsellor --> UC3
    Counsellor --> C1
    C1 --> C2
    C2 --> C3
    C2 --> C4
```

## Actor summary

| Actor | How it is obtained | Key restriction |
| --- | --- | --- |
| Visitor | No account | Can only use public/auth endpoints; all sensitive public mutations are rate limited. |
| Student | Public self-registration and email OTP verification | Cannot create admin/counsellor accounts; sees only own data. |
| Admin | Interactive CLI (`scripts.create_admin --role admin`) or authenticated admin action for counsellors | No hardcoded credentials; catalogue verification requires a source reference. |
| Counsellor | CLI or admin dashboard | Sees only actively assigned students; note writes/deletes use optimistic concurrency. |

## Use cases intentionally excluded

Marksheet upload, live admission/cut-off lookup, automated fee or scholarship calculation, admissions decisions, automatic model retraining from feedback, and multi-tenant institution management are **not** implemented. These are documented as limitations rather than simulated features.
