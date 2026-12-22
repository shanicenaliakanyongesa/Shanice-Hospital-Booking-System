# AI Usage Reflection

## 1. How I used AI across the project

I used GitHub Copilot inside VS Code and ChatGPT throughout the Savannah Clinic
assessment.

- **System design:** I used AI to review requirements, identify architecture layers,
  examine PostgreSQL constraints, and compare scheduling and concurrency approaches.
- **Implementation:** Copilot generated and inspected Python, FastAPI, Pydantic,
  SQLAlchemy, Alembic, and test code. I reviewed generated code against the project
  requirements and existing modules.
- **Testing:** I used AI to identify missing edge cases and improve test coverage,
  including timezone boundaries, overlaps, rescheduling rollback, and concurrent
  booking behavior.
- **Documentation and deployment preparation:** I used AI to organize technical
  documentation and verify environment, Render, Neon, migrations, and GitHub Actions
  configuration.

AI-assisted changes were not accepted solely because they were generated. I reviewed
the source, ran tests, and verified database behavior where possible.

I do not have a retained transcript of the exact prompt that prompted the availability
optimization, so this reflection does not claim a verbatim prompt or an interaction
that cannot be supported by project records.

## 2. Example where AI improved the work

AI review identified that availability could be inefficient if one database conflict
query was executed for every generated 30-minute slot. It suggested loading the
doctor's periods and active appointment intervals first, then evaluating candidate
slots in memory. I accepted this direction because it reduces repeated database calls
and keeps the booking decision rules consistent. The implementation and query-bound
tests were reviewed locally.

AI review also helped identify the need to separate the restricted `clinic_app`
runtime role from the privileged migration role. I corrected the environment
configuration to use a Neon pooled runtime connection and a direct migration
connection.

## 3. Example where AI output was wrong or incomplete

One AI-assisted review initially treated all availability and booking checks as
sufficient when represented in application code, without emphasizing the need for
final PostgreSQL concurrency constraints. This would have been incomplete for a
double-booking implementation. I caught this through database and requirements
review and retained the partial unique index and GiST exclusion constraint as final
database safeguards.

Another documentation pass needed correction because it summarized test and
deployment results as if they had all been re-verified. I corrected the text to
distinguish locally verified results from historical reports and to avoid claiming
live endpoint verification where none was performed.

## 4. Decisions I made without AI

**I chose to retain PostgreSQL rather than migrate to MongoDB.** PostgreSQL was
already part of the assessment stack and supported exact transaction, partial-index,
and GiST exclusion features required to protect active appointments. I trusted this
choice because the data has stable relationships and concurrency integrity is a
primary requirement.

**I maintained a zero-cost hosting strategy.** I selected Render Free and Neon Free
hosting because the assessment did not authorize paid services. I also chose to keep
GitHub Actions free by using its hosted runner and isolated test PostgreSQL service.
I considered cold starts and idle database wake-up behavior as known free-tier
limitations rather than hiding them.

## Approval boundary

AI suggestions are proposals until I review and approve them. I use tests,
database constraints, source inspection, and security review to catch incorrect or
overconfident output. No credentials or database modifications were accepted
without verification.
