# AI Usage Reflection – Savannah Clinic Booking System

## 1. How I Used AI

I used GitHub Copilot in VS Code and ChatGPT throughout the project to assist with:

- **System design:** Understanding requirements, planning the architecture and evaluating database and scheduling approaches.
- **Development:** Writing and reviewing Python, FastAPI, SQLAlchemy, Pydantic and database migration code.
- **Testing:** Identifying missing test cases, particularly appointment overlaps, timezone handling, rescheduling and simultaneous bookings.
- **Documentation and deployment:** Reviewing technical documentation, environment configuration, Neon, Render and GitHub Actions.

I reviewed AI-generated suggestions before accepting them and used testing and code inspection to verify the results.

## 2. How AI Improved My Work

AI helped me identify an opportunity to improve the doctor's availability endpoint.

Instead of querying the database separately for every 30-minute appointment slot, I used an approach that retrieves existing appointments once and checks potential time slots in application memory. This reduces repeated database queries.

AI also helped me identify the importance of separating the restricted application database account from the database migration account.

## 3. Where AI Was Wrong or Incomplete

One AI suggestion focused too much on checking appointment availability in application code without sufficiently addressing simultaneous booking requests.

I recognized that two patients could attempt to book the same doctor at the same time. I retained PostgreSQL database safeguards, including unique indexes and GiST exclusion constraints, to prevent conflicting active appointments.

I also corrected AI-assisted documentation where testing or deployment results were described as verified without sufficient evidence.

## 4. Decisions I Made Independently

I made several important decisions based on the assessment requirements:

- **PostgreSQL:** I retained PostgreSQL because its transactions and database constraints provide strong protection against duplicate and overlapping appointments.
- **Scheduling:** I chose to calculate availability dynamically rather than storing every possible 30-minute slot.
- **Hosting:** I selected Render Free and Neon Free to keep the project within a zero-cost hosting budget.
- **Testing:** I ensured that booking, cancellation, rescheduling and concurrency scenarios were covered by automated tests.

## 5. Lessons Learned

AI helped me work faster, explore different solutions and identify potential problems. However, I learned that generated code and recommendations still require independent review and testing.

My responsibility was to understand the requirements, evaluate suggestions, correct mistakes and ensure the final implementation worked as expected.

**I used AI as a development assistant, but I remained responsible for the technical decisions, code quality, testing and final solution.**
