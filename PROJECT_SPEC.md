# QueueLess product specification

The approved starter scope is Milestones 0 through 2. The broader requirements below describe the product vision and future scope. Current behavior is tracked in PROGRESS.md.

## 3. Project identity

- Product name: QueueLess
- Abbreviation: QLS
- Repository name: QueueLess
- Tagline: Your time matters. Wait virtually, not physically.
- Product category: Intelligent real-time virtual queue management platform
- Application type: Responsive full-stack web application
- Business model: B2B2C
- Primary market: India
- Initial target users: College offices, salons, service centres, college events and small businesses
- Future target users: Clinics, diagnostic centres, banks and government service offices
- Architecture: Simple modular monolith
- Development methodology: Incremental, milestone-based and use-case-driven development

QueueLess is a working project name. Do not claim trademark ownership, verified market uniqueness or existing commercial adoption.

## 4. Problem statement

People frequently spend considerable time physically waiting in queues at salons, colleges, clinics, banks, service centres, government offices and other establishments.

Traditional queue management systems have several problems:

- Customers must remain physically present while waiting.
- Customers do not know when their turn will arrive.
- Waiting areas become overcrowded.
- Customers cannot effectively plan their time.
- Businesses rely on paper tokens or manually maintained customer lists.
- Employees struggle to coordinate multiple service counters.
- Customers may miss their turns.
- Waiting-time estimates are unreliable.
- Businesses lack useful operational analytics.
- Customers cannot easily monitor queue progress remotely.
- Traditional appointment systems do not always accommodate walk-in demand.

The fundamental problem is inefficient, unpredictable and unnecessary physical waiting.

QueueLess should solve this problem through digital queue participation, transparent queue information, fair scheduling and intelligent waiting-time estimation.

## 5. Proposed solution

Build a digital platform that allows customers to remotely join service queues, receive digital tokens, monitor their queue position, view estimated waiting times and receive notifications when their turn approaches.

Businesses should be able to configure their organizations, branches, services, employees, service counters and queue policies.

Service operators should be able to manage queues through a dedicated dashboard.

The platform must support both remote customers and physical walk-in customers.

QueueLess should help customers spend their waiting time productively instead of physically standing in a queue.

The system should improve transparency and operational efficiency without guaranteeing exact service times.

## 6. Example real-world workflow

Consider a salon with two active service counters and ten waiting customers.

A customer opens QueueLess, discovers the salon, selects a haircut service and views the current queue status.

The customer joins the virtual queue and receives a digital token such as A-011.

The application displays:

- Token number.
- Current queue position.
- Number of customers ahead.
- Estimated waiting-time range.
- Business name.
- Service name.
- Current token status.
- Check-in instructions.

The customer can continue other activities while monitoring the queue.

When their turn approaches, QueueLess sends an in-app notification.

The customer arrives at the salon and checks in.

The operator calls the customer, starts the service and completes it.

The system updates the remaining queue automatically.

The business dashboard records waiting-time and service-duration statistics.

This is the fundamental end-to-end workflow that the completed application must implement.

## 7. Product goals

The completed application should:

1. Reduce unnecessary physical waiting.
2. Provide transparent queue information.
3. Enable remote queue participation.
4. Generate reliable digital tokens.
5. Improve service counter coordination.
6. Provide fair queue scheduling.
7. Prevent duplicate tokens.
8. Prevent invalid token state transitions.
9. Support real-time queue synchronization.
10. Provide useful business analytics.
11. Support multiple organizations and branches.
12. Maintain secure user authentication.
13. Protect customer and business data.
14. Work on desktop and mobile browsers.
15. Be suitable for real-world pilot testing.
16. Demonstrate strong software engineering fundamentals.
17. Be documented sufficiently for future contributors and technical interviews.

## 8. Approved technology stack

### Backend

Use:

- Python, preferably a stable supported version such as Python 3.12 or another compatible version available in the environment.
- FastAPI.
- Uvicorn.
- Pydantic for request validation and response models.
- Standard Python libraries wherever practical.
- A simple PostgreSQL database connectivity library such as Psycopg when database integration begins.
- Python virtual environments for local dependency isolation.
- A requirements.txt file with appropriate dependency versions.

Use Python type hints consistently.

Use clear modular code.

Prefer synchronous database access initially if it simplifies development. Introduce asynchronous database access only if there is a justified need.

Do not introduce a complicated ORM or multiple database access libraries without explaining why they are necessary.

### Frontend

Use:

- React.
- TypeScript.
- Vite.
- Tailwind CSS.
- React Router.
- Lucide React icons.
- Native Fetch API or one simple HTTP client.
- Supabase JavaScript client for authentication.
- Recharts for analytics when required.

Introduce additional frontend libraries only when justified.

Avoid unnecessary global state management libraries.

Start with React's built-in state management and context where appropriate.

### Database

Use:

- Supabase-hosted PostgreSQL.
- SQL.
- Relational database constraints.
- Foreign keys.
- Appropriate indexes.
- PostgreSQL transactions.
- Versioned SQL migration files maintained in the repository.

Initially, database migration files may be applied manually using the Supabase SQL Editor.

Maintain a clear record of which migrations have been applied.

Do not automatically execute destructive database migrations.

### Authentication

Use Supabase Auth.

Supabase Auth should handle:

- Customer registration.
- Email and password login.
- Email verification where configured.
- Session management.
- Password recovery.
- Authentication token issuance.

FastAPI must independently validate Supabase-issued access tokens and enforce application-level permissions.

Do not build a second independent password authentication system.

### Real-time communication

Use FastAPI WebSockets in a later milestone.

Initially, REST APIs and controlled polling may be used for basic queue tracking.

Introduce WebSockets after the core queue lifecycle is stable.

### Testing

Use:

- Pytest.
- FastAPI TestClient or an appropriate HTTP testing client.
- Python's built-in unittest.mock utilities when needed.
- Basic frontend component testing when justified.
- Playwright for end-to-end testing in a later phase.

Do not introduce unnecessary testing frameworks.

### Machine learning

Introduce later:

- Python.
- Pandas.
- NumPy.
- Scikit-learn.

Keep the initial prediction module within the Python backend.

Do not create a separate machine learning microservice unless there is a demonstrated need.

### Version control and deployment

Use:

- Git.
- GitHub.
- Codex cloud development environment.
- Visual Studio Code for local development when needed.
- GitHub Actions for automated checks in a later phase.
- Vercel as a proposed frontend hosting provider.
- Render as a proposed backend hosting provider.
- Supabase as the managed database and authentication provider.

Verify deployment provider limitations before deployment.

Use free or low-cost development options wherever practical.

Do not create paid resources without approval.

## 9. Explicitly excluded technologies

Do not use:

- Java.
- Spring Boot.
- Spring Security.
- Maven.
- Hibernate.
- Flyway.
- JUnit.
- Mockito.
- Docker.
- Docker Compose.
- Kubernetes.
- Apache Kafka.
- Redis.
- Testcontainers.
- Terraform.
- Unnecessary microservices.
- Complex enterprise cloud infrastructure.
- Paid SMS services during initial development.

Do not introduce technologies merely to make the project appear more advanced.

The project should demonstrate depth through implementation quality, algorithms, security, database design, reliability and real-world usefulness.

## 10. System architecture

Use a simple modular monolith.

The application should consist of:

1. A React and TypeScript frontend.
2. A Python and FastAPI backend.
3. A Supabase PostgreSQL database.
4. Supabase Auth for authentication.
5. A future machine learning prediction module within the Python backend.

The frontend communicates with FastAPI through REST APIs.

Real-time communication will later use WebSockets.

The frontend communicates with Supabase Auth for authentication operations.

The frontend sends the user's Supabase access token to FastAPI for authenticated requests.

FastAPI validates the access token, determines the user's identity and checks application permissions.

FastAPI communicates securely with PostgreSQL.

All critical queue operations must pass through FastAPI.

The frontend must not directly modify queue-related database tables.

The backend must enforce:

- Queue ordering.
- Token lifecycle rules.
- Customer eligibility.
- Business policies.
- Counter availability.
- Authorization.
- Tenant isolation.
- Transaction consistency.

Maintain a clear separation between authentication and application authorization.

## 11. User roles

### Customer

A customer should eventually be able to:

- Register.
- Log in.
- Log out.
- Recover their password.
- Manage their profile.
- Discover participating businesses.
- Search businesses by name, category and location.
- View business details.
- Select a branch.
- Select a service.
- View queue availability.
- View estimated waiting times.
- Join a virtual queue.
- Receive a digital token.
- Track queue position.
- View customers ahead.
- Receive real-time queue updates.
- Receive approaching-turn notifications.
- Check in at the business.
- Cancel an active token.
- View previous tokens.
- Submit feedback.
- Manage notification preferences.

### Service operator

A service operator should eventually be able to:

- Log in securely.
- Access assigned organizations, branches and counters.
- View waiting customers.
- View checked-in customers.
- Generate tokens for physical walk-in customers.
- Call the next eligible customer.
- Start a service.
- Complete a service.
- Mark a customer as a no-show according to policy.
- Pause a counter.
- Reopen a counter.
- View relevant operational statistics.

### Business administrator

A business administrator should eventually be able to:

- Register and manage their organization.
- Create and manage branches.
- Configure services.
- Configure estimated service durations.
- Create service counters.
- Manage employees.
- Assign operators to counters.
- Configure operating hours.
- Configure queue capacity.
- Configure check-in rules.
- Configure cancellation and no-show policies.
- Monitor live queues.
- View historical analytics.
- Manage business settings.

### Platform administrator

A platform administrator should eventually be able to:

- Manage registered organizations.
- Review business verification.
- Review abuse reports.
- Manage platform-level permissions.
- Monitor system health.
- Review authorized audit logs.
- Suspend organizations or accounts when appropriate.

Platform administration is a later feature and must not delay the initial MVP.

All permissions must be enforced on the backend.

Users must not be able to grant themselves administrative or operator privileges.

## 12. Customer journey

The intended customer journey is:

1. Open the QueueLess website.
2. Browse or search for a participating business.
3. Select a business.
4. Select a branch.
5. Select a service.
6. View current queue information.
7. Authenticate if required.
8. Join the queue.
9. Receive a digital token.
10. Monitor queue position.
11. Receive an approaching-turn notification.
12. Arrive at the business.
13. Check in.
14. Wait until called.
15. Receive the service.
16. View completion status.
17. Optionally provide feedback.

Do not expose private information about other customers.

The customer experience should be simple enough for a person unfamiliar with technology to use.

## 13. Core functional modules

### Authentication module

Handle Supabase authentication integration, access-token validation, current-user identification and secure authorization.

### User management module

Manage application user profiles, preferences and account status.

### Organization module

Manage registered businesses and organization-level data isolation.

### Branch module

Manage physical business locations.

### Service module

Manage service categories, availability, duration and queue policies.

### Counter module

Manage service counters, employee assignments, supported services and availability.

### Queue module

Manage queue creation, opening, closing, capacity, eligibility and ordering.

### Token module

Manage token generation, token lookup, cancellation, check-in, no-show handling and completion.

### Scheduling module

Determine which eligible customer should be assigned to an available counter.

### Waiting-time estimation module

Calculate approximate waiting times based on current queue state and historical service durations.

### Notification module

Manage queue confirmations, approaching-turn notifications, customer calls, delays and cancellations.

### QR check-in module

Provide secure, expiring, single-use check-in credentials in a later milestone.

### Analytics module

Calculate operational statistics from actual queue and service data.

### Audit module

Record important administrative and operational actions without exposing unnecessary personal information.

## 14. Token lifecycle

Implement a clearly defined token state machine.

Potential token states:

- CREATED
- WAITING
- CHECKED_IN
- CALLED
- IN_SERVICE
- COMPLETED
- CANCELLED
- NO_SHOW
- EXPIRED

The normal lifecycle is:

CREATED → WAITING → CHECKED_IN → CALLED → IN_SERVICE → COMPLETED

Define valid alternative transitions.

Examples:

- WAITING → CANCELLED
- CHECKED_IN → CANCELLED, when allowed by policy
- CALLED → NO_SHOW, after the configured grace period
- WAITING → EXPIRED, according to queue policy

Prevent invalid state transitions.

A completed, cancelled, expired or no-show token must not be silently reactivated.

The backend must validate every state transition.

Define which roles can perform each transition.

Define how physical walk-in customers enter the queue.

Define how late arrivals and missed turns affect queue position.

An absent customer must not indefinitely block other eligible customers.

The initial scheduling policy should preserve FIFO fairness among eligible customers.

Remote customers who have not checked in should be handled according to an explicitly documented grace-period and eligibility policy.

Do not invent complicated scheduling rules before documenting the basic policy.

## 15. Digital token generation

Each customer joining a queue should receive a unique token.

Potential human-readable token format:

- A-001
- A-002
- A-003

Define the meaning of the prefix and the sequence number.

Use a separate internal unique identifier for each token.

A human-readable token number should be unique within its documented queue and operating-date scope.

Do not use a simple count of existing database rows plus one to generate production token numbers.

Use a transaction-safe sequence or another atomic database mechanism.

Prevent duplicate token creation when multiple customers join simultaneously.

Prevent multiple active tokens for the same customer and queue where prohibited.

Physical walk-in tokens must follow the same scheduling and lifecycle rules.

## 16. Data structures and algorithms

QueueLess must demonstrate meaningful computer science concepts.

Implement the core queue engine using Python.

Use appropriate data structures such as:

- collections.deque for efficient FIFO queue operations.
- Dictionaries for efficient token lookup.
- Sets for duplicate detection.
- heapq for min-heap-based counter availability simulation.
- Enumerations for token and counter states.
- Dataclasses or appropriate domain classes for structured business objects.

Potential algorithms include:

- FIFO queue scheduling.
- Queue position calculation.
- Eligible-customer selection.
- Eligible-counter assignment.
- Token lifecycle validation.
- Duplicate detection.
- Waiting-time estimation.
- Min-heap-based service scheduling simulation.
- Moving-average calculations.
- Historical service-duration analysis.

Explain the time and space complexity of important algorithms.

Use object-oriented programming where it improves clarity.

Do not force every function into a class.

Use appropriate design patterns only when they genuinely improve maintainability.

The production database must remain the authoritative source of queue state.

In-memory collections may be used for the learning prototype, local demonstrations and temporary calculations.

Do not use in-memory collections as the sole production persistence mechanism.

## 17. Waiting-time estimation

Begin with a simple deterministic baseline.

Approximate waiting time:

Estimated waiting time = number of customers ahead × average service duration ÷ number of eligible active counters.

Document the limitations of this formula.

It does not fully account for active services, different service durations or counter availability.

Improve the estimator gradually by considering:

- Remaining duration of active services.
- Different service types.
- Different service durations.
- Number of active counters.
- Counter service capabilities.
- Historical average service duration.
- Customer cancellations.
- No-shows.
- Current queue ordering.
- Business operating hours.

Later, implement a min-heap-based scheduling simulation.

The simulation should estimate when each eligible counter becomes available and assign waiting customers accordingly.

Do not display falsely precise estimates.

Display approximate ranges when appropriate.

Handle situations where:

- No eligible counter is available.
- The queue is empty.
- The business is closed.
- Historical service data is unavailable.
- A service counter becomes unavailable.

Do not divide by zero.

Clearly distinguish estimated waiting time from guaranteed service time.

## 18. Counter management

Each service counter should have:

- Unique identifier.
- Branch association.
- Counter name or number.
- Supported services.
- Assigned operator where applicable.
- Availability status.
- Current token where applicable.

Potential counter states:

- AVAILABLE
- BUSY
- PAUSED
- CLOSED

A counter must not serve multiple customers simultaneously unless a separately designed service model explicitly permits it.

An operator must not claim a customer already assigned to another counter.

When a counter is paused, define how any ongoing service is handled.

When a service completes, the counter should become available according to business policy.

## 19. Concurrency and transaction safety

The application must eventually handle simultaneous requests correctly.

Prevent:

- Duplicate token numbers.
- Duplicate active tokens.
- Two operators claiming the same customer.
- Two customers being assigned to the same occupied counter.
- Invalid token state transitions.
- Lost updates.
- Duplicate processing caused by retried requests.

Use appropriate PostgreSQL features:

- Transactions.
- Unique constraints.
- Foreign keys.
- Row-level locking where necessary.
- Atomic updates.
- Appropriate transaction isolation.
- Idempotency mechanisms for critical operations.

Do not rely exclusively on Python threading locks or in-memory state for production consistency.

Ensure critical multi-step operations occur within a database transaction.

Document the chosen concurrency strategy.

Add tests for simultaneous queue joining and simultaneous call-next operations.

## 20. Supabase database requirements

Use Supabase-hosted PostgreSQL as the production-oriented database.

Potential database tables include:

- profiles
- organizations
- organization_memberships
- branches
- services
- counters
- counter_services
- operator_assignments
- operating_hours
- queues
- tokens
- service_sessions
- queue_events
- notifications
- feedback
- audit_logs

Use Supabase Auth's user identifiers for application user identity.

Do not create another password-storage table.

For each table, define:

- Primary key.
- Foreign keys.
- Required fields.
- Optional fields.
- Data types.
- Unique constraints.
- Indexes.
- Relationships.
- Data ownership.
- Created and updated timestamps.

Use UUIDs or another justified identifier strategy.

Use appropriate normalization.

Use database constraints to enforce critical invariants.

Store timestamps consistently using timezone-aware values.

Display times in the appropriate local timezone.

Support Asia/Kolkata for the initial Indian deployment.

Do not create unnecessary tables before their features are needed.

## 21. Database migration strategy

Do not use Flyway or introduce a complex migration framework initially.

Maintain versioned SQL files in a dedicated repository directory.

Potential structure:

supabase/
  migrations/
    001_initial_schema.sql
    002_queue_and_tokens.sql
    003_counter_assignments.sql
    004_notifications.sql

These filenames are illustrative. Create migrations only as required.

Each migration should have:

- A clear purpose.
- Documented prerequisites.
- Appropriate constraints.
- Safe execution instructions.
- A record of expected schema changes.

Maintain a migration application record so that migrations are not accidentally executed repeatedly.

When Supabase setup is required, provide beginner-friendly instructions for applying the SQL through the Supabase SQL Editor.

Do not execute destructive schema changes without approval.

Do not modify production data during testing.

## 22. Supabase connectivity

Use secure PostgreSQL connections.

Evaluate the Supabase direct database connection and session pooler based on environment network compatibility.

Use a connection method appropriate for transaction-safe backend operations.

Document any connection limitations.

Use environment variables for sensitive configuration.

Potential backend environment variables:

- DATABASE_URL
- SUPABASE_URL
- SUPABASE_JWKS_URL, if required by the selected token verification method
- FRONTEND_URL
- APP_ENV

Potential frontend environment variables:

- VITE_API_BASE_URL
- VITE_SUPABASE_URL
- VITE_SUPABASE_PUBLISHABLE_KEY

Use the appropriate current Supabase key terminology.

Only public client-safe configuration may appear in frontend environment variables.

Never expose database credentials or privileged Supabase keys to the browser.

Never hardcode real credentials.

Create .env.example files containing placeholders.

Never commit actual .env files.

Use TLS for database connections.

Use a dedicated least-privilege database role where practical.

Review Supabase Data API exposure, grants and row-level security.

Do not assume row-level security protects privileged database connections automatically.

FastAPI must enforce tenant isolation independently.

## 23. Authentication and authorization architecture

Use Supabase Auth for identity management.

The frontend should use the Supabase client for registration, login, logout and session handling.

Authenticated frontend requests should send the user's access token to FastAPI.

FastAPI must verify:

- Token signature.
- Expected issuer.
- Expected audience where applicable.
- Expiration.
- Valid user identity.

Use an appropriate supported verification approach for the Supabase project's signing-key configuration.

Do not merely decode a JWT without validating its signature.

Do not trust roles supplied by the frontend.

Application roles and organization memberships must be verified against trusted backend-controlled data.

A customer must not access another customer's private token.

An operator must not access an unrelated organization's queues.

A business administrator must not access another business's private information.

Platform administrator privileges must be explicitly controlled.

Do not allow self-assignment of privileged roles.

Document the registration and employee invitation workflow.

## 24. REST API design

Use versioned REST APIs.

Potential endpoints:

### System

- GET /api/v1/health

### User profile

- GET /api/v1/me
- PATCH /api/v1/me

### Business discovery

- GET /api/v1/businesses
- GET /api/v1/businesses/{business_id}
- GET /api/v1/branches/{branch_id}/services

### Queue operations

- GET /api/v1/queues/{queue_id}
- POST /api/v1/queues/{queue_id}/join
- GET /api/v1/queues/{queue_id}/status

### Token operations

- GET /api/v1/tokens/{token_id}
- GET /api/v1/me/tokens
- POST /api/v1/tokens/{token_id}/cancel
- POST /api/v1/tokens/{token_id}/check-in

### Operator operations

- POST /api/v1/counters/{counter_id}/call-next
- POST /api/v1/tokens/{token_id}/start
- POST /api/v1/tokens/{token_id}/complete
- POST /api/v1/tokens/{token_id}/no-show
- POST /api/v1/counters/{counter_id}/pause
- POST /api/v1/counters/{counter_id}/reopen

### Business administration

- Organization management endpoints.
- Branch management endpoints.
- Service management endpoints.
- Counter management endpoints.
- Employee management endpoints.
- Queue policy management endpoints.

### Analytics

- GET /api/v1/analytics/overview
- GET /api/v1/analytics/waiting-times
- GET /api/v1/analytics/service-performance

These endpoints are proposed contracts and may be refined during implementation.

Use appropriate HTTP methods and status codes.

Use Pydantic models for request validation and response serialization.

Provide consistent error responses.

Use pagination and filtering where appropriate.

Use FastAPI's automatically generated OpenAPI documentation and Swagger UI.

Do not expose secrets or internal stack traces through public API responses.

## 25. Real-time queue updates

Introduce real-time communication after the REST-based core application works.

Use FastAPI WebSockets.

Potential events:

- TOKEN_CREATED
- TOKEN_CANCELLED
- CUSTOMER_CHECKED_IN
- CUSTOMER_CALLED
- SERVICE_STARTED
- SERVICE_COMPLETED
- CUSTOMER_NO_SHOW
- COUNTER_PAUSED
- COUNTER_REOPENED
- QUEUE_UPDATED
- ESTIMATE_UPDATED

Publish relevant updates only after successful database transactions.

Authorize WebSocket connections and subscriptions.

Do not broadcast private customer information to unrelated users.

Handle:

- Network disconnection.
- Reconnection.
- Missed events.
- Stale frontend state.
- Duplicate events.
- Out-of-order events.

After reconnection, retrieve authoritative queue state through the REST API.

A simple in-process WebSocket connection manager is acceptable for a documented single-instance deployment.

Do not claim that an in-process connection manager automatically supports multiple backend instances.

Do not introduce Redis or Kafka to solve this during initial development.

## 26. Notification system

Begin with in-app notifications.

Potential notification types:

- Queue joining confirmation.
- Approaching turn.
- Customer called.
- Unexpected delay.
- Token cancellation.
- Service completion.

Display notification timestamps and read/unread status.

Avoid repeatedly sending the same approaching-turn notification.

Introduce browser notifications or email notifications only when justified.

Do not require paid SMS providers.

Do not require customers to enable notifications to use the application.

Clearly explain that in-app notifications alone may not reach users when the website is closed.

## 27. QR check-in

Introduce QR check-in after the basic queue lifecycle works.

The QR code should represent a secure, limited-purpose check-in credential.

Requirements:

- Expiration.
- Single-use verification.
- Association with the correct token.
- Appropriate business and branch validation.
- Protection against replay.
- Server-side verification.

Do not encode sensitive personal information in the QR code.

Do not treat possession of a predictable token number as sufficient authentication.

Provide a manual verification-code alternative where appropriate.

The initial MVP may use operator-assisted check-in before QR functionality is introduced.

## 28. Website design and branding

Create a polished, modern, premium SaaS-style website.

The website should look like a genuine startup product rather than a generic student project.

Design direction:

- Primary brand color: Deep teal or emerald.
- Secondary color: Dark navy or slate.
- Background: White and subtle neutral surfaces.
- Typography: Inter or another readable modern sans-serif font.
- Clean and consistent spacing.
- Professional typography hierarchy.
- Accessible color contrast.
- Restrained shadows.
- Modern iconography.
- Subtle purposeful animations.
- Responsive layouts.

Create a simple QueueLess wordmark or logo treatment using appropriate typography and iconography.

Use a consistent visual identity throughout the website.

Avoid:

- Excessive gradients.
- Excessive glassmorphism.
- Random decorative elements.
- Overcrowded dashboards.
- Unnecessary animations.
- Generic template-like layouts.
- Fake testimonials.
- Fake business partnerships.
- Fake adoption statistics.

Use reusable design components.

Potential components:

- Button.
- Input.
- Select.
- Card.
- Modal.
- Badge.
- Navbar.
- Sidebar.
- Status indicator.
- Digital token card.
- Queue progress indicator.
- Loading skeleton.
- Empty state.
- Error state.
- Confirmation dialog.
- Notification item.

Use semantic HTML and accessible labels.

Support keyboard navigation and visible focus states.

Aim for WCAG 2.2 AA accessibility where practical.

## 29. Public website pages

Eventually create:

- Landing page.
- How it works.
- Business discovery.
- Business details.
- Service selection.
- About QueueLess.
- For businesses.
- Login.
- Registration.
- Password recovery.
- Help and contact.
- Privacy information.

The public website should clearly explain what QueueLess does before requiring registration.

## 30. Landing page requirements

Create a high-quality landing page containing:

### Navigation bar

Include:

- QueueLess logo or wordmark.
- Home.
- How it works.
- Explore businesses.
- For businesses.
- Login.
- Get started.

### Hero section

Communicate a clear value proposition.

Suggested headline:

Stop waiting in line. Start living your time.

Suggested supporting text:

Join virtual queues, track your turn in real time and arrive when you're needed.

Include a primary customer call to action and a secondary business call to action.

Include an attractive digital-token preview showing:

- Example token number.
- Example queue position.
- Example estimated waiting time.
- Example business name.
- Example queue status.

Clearly label example data as a demonstration.

### Problem section

Explain the inconvenience of traditional physical queues.

### How it works section

Explain the process in three or four simple steps:

1. Find a business.
2. Join its queue.
3. Track your turn.
4. Arrive when needed.

### Supported categories

Show potential categories such as:

- Salons.
- College offices.
- Service centres.
- Clinics.
- Events.
- Banks.

Do not imply actual partnerships or participating businesses unless they exist.

### Customer benefits

Explain:

- Less unnecessary physical waiting.
- Better time management.
- Transparent queue status.
- Convenient digital tokens.
- Real-time updates.

### Business benefits

Explain:

- Organized service queues.
- Better counter coordination.
- Improved operational visibility.
- Useful service analytics.
- Better customer experience.

### FAQ section

Answer common questions about:

- Joining queues.
- Digital tokens.
- Estimated waiting times.
- Missing a turn.
- Cancelling a token.
- Business registration.

### Footer

Include appropriate navigation, project identity, contact placeholders where clearly identified and privacy information.

Do not invent real contact details.

## 31. Business discovery page

Create a searchable business directory.

Potential features:

- Search by business name.
- Filter by business category.
- Filter by city or area.
- View available services.
- View current queue availability.
- View approximate waiting-time ranges.
- View business operating status.

Each business card may display:

- Business name.
- Category.
- Location.
- Available services.
- Queue status.
- Approximate waiting time.
- View details action.

Use clearly labelled fictional demonstration businesses until actual businesses are registered.

Do not fabricate reviews or ratings.

## 32. Business details and service selection

Display:

- Business name.
- Business category.
- Branch information.
- Location.
- Operating hours.
- Available services.
- Service duration estimates.
- Active counters where appropriate.
- Current queue status.
- Estimated waiting time.
- Queue joining action.

Before joining, display relevant check-in, cancellation and no-show policies.

Prevent queue joining when the queue is closed or full.

The backend must enforce these conditions independently of the frontend.

## 33. Customer dashboard

Create a responsive customer dashboard.

The active digital token should be the most prominent element.

Display:

- Token number.
- Business name.
- Service name.
- Current queue position.
- Number of customers ahead.
- Estimated waiting-time range.
- Current status.
- Check-in action.
- Cancellation action.
- Notifications.
- Queue progress.
- Last updated time.

Additional sections:

- Previous tokens.
- Completed services.
- Cancelled tokens.
- Profile settings.
- Notification preferences.

On mobile devices, prioritize active-token information and essential actions.

## 34. Operator dashboard

Create a professional service operator dashboard.

Display:

- Assigned organization.
- Assigned branch.
- Assigned counter.
- Counter availability.
- Current customer token.
- Next eligible customer.
- Waiting customers.
- Checked-in customers.
- Queue length.
- Relevant waiting-time estimates.

Provide actions:

- Call next.
- Start service.
- Complete service.
- Mark no-show.
- Generate walk-in token.
- Pause counter.
- Reopen counter.

Disable invalid actions in the frontend and reject them on the backend.

Show clear confirmation and error messages.

The operator dashboard must be optimized for fast daily use.

## 35. Business administrator dashboard

Create a professional dashboard for business owners and administrators.

Potential sections:

- Overview.
- Live queues.
- Branches.
- Services.
- Counters.
- Employees.
- Operating hours.
- Queue policies.
- Analytics.
- Settings.

Overview metrics may include:

- Customers currently waiting.
- Customers served today.
- Active counters.
- Average waiting time.
- Average service duration.
- Cancelled tokens.
- No-shows.

Do not present mock statistics as actual business performance.

Use actual backend data once the relevant modules are implemented.

## 36. Business analytics

Eventually implement:

- Total customers served.
- Average waiting time.
- Median waiting time.
- Average service duration.
- Daily queue volume.
- Peak demand periods.
- Cancellation rate.
- No-show rate.
- Counter utilization.
- Service-specific performance.
- Historical trends.

Define each metric precisely.

Distinguish time spent in the virtual queue from physical waiting after check-in.

Do not claim physical waiting-time reduction unless the required measurements exist.

Use Recharts or another simple visualization library when charts are required.

Provide date filters and appropriate empty states.

## 37. General frontend requirements

Every relevant page should support:

- Loading states.
- Empty states.
- Error states.
- Success feedback.
- Form validation.
- Responsive layouts.
- Accessible labels.
- Keyboard navigation.
- Visible focus states.
- Appropriate confirmation dialogs.

Use reusable components.

Keep frontend API communication in a dedicated module.

Avoid duplicating API URLs across components.

Use TypeScript interfaces or types for API request and response models.

Do not hardcode production API URLs.

Do not store sensitive backend credentials in frontend code.

Do not create fake functionality where buttons only manipulate unrelated hardcoded values.

Demonstration mode is permitted initially, but it must be clearly identified and connected to the actual development backend where practical.

## 38. Security and privacy requirements

Implement security from the beginning.

Requirements include:

- Secure Supabase authentication.
- Server-side token validation.
- Backend authorization.
- Role-based access control.
- Organization-level data isolation.
- Resource ownership validation.
- Input validation.
- Parameterized SQL queries.
- SQL injection prevention.
- Cross-site scripting prevention.
- Appropriate CSRF protection if cookie-based authentication is introduced.
- Restrictive CORS configuration.
- Secure secret management.
- Safe error responses.
- Rate limiting where justified.
- Audit logging.
- Secure QR verification.
- Data minimization.

Never commit actual credentials.

Never log authentication tokens or database passwords.

Do not expose private customer information.

Do not collect medical records or sensitive healthcare information in the initial application.

Do not implement automated medical triage.

Healthcare priority decisions must remain under qualified human supervision.

Use fictional non-sensitive demonstration data.

## 39. Important edge cases

Eventually address:

- Duplicate queue joining.
- Simultaneous token generation.
- Simultaneous call-next requests.
- Queue reaching maximum capacity.
- Customer cancellation.
- Late customer arrival.
- Missed turns.
- Business closing unexpectedly.
- Counter becoming unavailable.
- No eligible counter being available.
- Invalid token transitions.
- Invalid QR credentials.
- Expired QR credentials.
- Reused QR credentials.
- Notification failures.
- Network disconnection.
- Backend restart.
- Database connection failure.
- Database transaction failure.
- Unauthorized organization access.
- Unauthorized customer token access.
- Multiple browser tabs.
- Repeated requests.
- Stale frontend state.
- Time-zone boundaries.
- Physical walk-in customers without smartphones.

Document expected behaviour.

Add tests for critical cases.

## 40. Machine learning roadmap

Machine learning is a later enhancement.

Do not introduce it before the deterministic queue engine and waiting-time estimator are functional.

Collect appropriately minimized historical operational data.

Potential prediction features:

- Service category.
- Time of day.
- Day of week.
- Active counter count.
- Queue length.
- Historical service duration.
- Recent service throughput.
- Cancellation rate.
- No-show rate.

Potential approaches:

- Historical averages.
- Moving averages.
- Linear regression.
- Random forest regression.
- Gradient boosting regression if justified.

Use Pandas and NumPy for data preparation.

Use Scikit-learn for model training and evaluation.

Compare models against the deterministic baseline.

Use metrics such as mean absolute error and root mean squared error where appropriate.

Use time-based evaluation to reduce data leakage.

Do not use future information that would not be available at prediction time.

Do not claim improved accuracy without measured evidence.

Use clearly labelled synthetic data for early experiments.

If machine learning does not outperform the baseline, retain the simpler estimator.

Keep the prediction module inside the existing Python application initially.

## 41. Future enhancements

Allow future exploration of:

- Multi-stage service workflows.
- Hybrid appointments and walk-in queues.
- Travel-aware notifications.
- Geospatial business discovery.
- Multilingual support.
- Advanced counter assignment.
- Demand forecasting.
- QR-based queue joining.
- Progressive web application support.
- Configurable priority scheduling.
- Business report exports.

These are future enhancements.

Do not delay the initial MVP for these features.

## 42. Initial functional MVP scope

The first complete functional MVP should support:

- Customer registration and login.
- Business administrator login.
- Operator login.
- One demonstration organization and branch.
- Multiple services.
- Multiple counters.
- Business discovery.
- Service discovery.
- Digital token generation.
- FIFO scheduling.
- Queue position tracking.
- Basic waiting-time estimation.
- Customer cancellation.
- Operator-assisted check-in.
- Operator call-next action.
- Start-service action.
- Complete-service action.
- Counter pause and reopen.
- Basic operational statistics.
- Supabase PostgreSQL persistence.
- Responsive customer and business interfaces.

The underlying database model should support future multiple organizations and branches.

Do not delay the MVP for advanced analytics, QR scanning, machine learning, paid integrations or enterprise features.

## 47. Performance and reliability goals

Treat these as future engineering targets rather than current achievements:

- No duplicate tokens during concurrent joining.
- No double assignment of customers.
- Correct organization-level data isolation.
- Reliable queue recovery after backend restart.
- Meaningful coverage of critical backend logic.
- Responsive frontend performance.
- Reliable real-time synchronization.
- Measurable waiting-time estimation accuracy.
- Basic load-testing capability.

Record actual test conditions and measured results.

Do not fabricate benchmarks.

Do not claim production readiness without verification.
