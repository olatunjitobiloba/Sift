# Elisha: Backend (Cloud API)

1. I built the cloud API scaffold for Sift in Node.js, Express and TypeScript, with a /health endpoint, security middleware (helmet, CORS, a 100 KB request limit) and a build that passes tsc.
2. I wrote the OpenAPI 3 specification (15 operations covering auth, pairing, devices and commands), which passes Redocly validation, so the web and mobile teams can generate clients from one contract.
3. I set up and tested Docker Compose for PostgreSQL 15 and Redis 7, so any teammate can start the backend services with one command.
4. Key design decision: the API carries metadata only, never file content; a repeated command request with the same Idempotency-Key returns the original command instead of running twice, and a user asking for another user's device gets a 404.
5. Not finished: the database schema, auth endpoints and Redis command relay are designed but not built because of the code freeze; the plan is schema and migrations first, then auth, then the relay.