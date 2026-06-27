# `shared/`

Deliberately **tiny**. This holds only truly cross-cutting helpers that every
service genuinely shares and that carry no business logic:

- structured JSON logging + correlation-ID propagation (added in Phase 7)
- event payload schemas / event-name constants for the message bus (Phase 7)

**Why keep it minimal:** the whole point of microservices is independence. A fat
shared library quietly recouples services — change it and you must redeploy
everyone. Anything service-specific belongs in that service, not here.

Code here is copied into each image at build time (see each service's
Dockerfile in later phases); services never import across their own boundary at
runtime.
