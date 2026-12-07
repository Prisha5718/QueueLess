# QueueLess contributor instructions

- Use Python, FastAPI, Pydantic, React, TypeScript, Vite, Tailwind CSS and React Router. Use Pytest and HTTPX for API tests. Supabase PostgreSQL and Supabase Auth are planned for their approved milestones.
- Exclude Java, Spring Boot, Spring Security, Maven, Hibernate, Flyway, JUnit, Mockito, Docker, Docker Compose, Kubernetes, Kafka, Redis, Testcontainers, Terraform, microservices, complex enterprise infrastructure and initial paid SMS.
- Inspect Git and existing files before editing. Use readable typed code and preserve working behavior. Keep domain rules independent of HTTP and storage.
- Treat the demo as development-only. Validate input, keep credentials outside version control and frontend builds, scope CORS, and enforce tenant and role authorization when those features land.
- Test domain rules and API behavior, run Python syntax and lint checks, run frontend type checking and build, and review the Git diff. Report actual outcomes.
- Update README and PROGRESS when behavior or verification changes. Explain key decisions in docs.
- Follow PROJECT_SPEC.md and ROADMAP.md. Require user approval before beginning a new milestone. Preserve the existing GitHub repository and protect main. Coordinate public deployment and external resource creation with the user.
