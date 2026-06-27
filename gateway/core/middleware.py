"""
Correlation-ID propagation.

Why: in a microservices system one user action fans out across several
services. A correlation (request) ID generated at the edge and forwarded
downstream lets you stitch all those logs back into one story. The gateway is
the right place to mint it: it's the single front door. If the caller already
sent an X-Request-Id we keep it (useful for client-side tracing); otherwise we
generate one. The proxy forwards it downstream and Celery tasks carry it too
(Phase 7).
"""
import uuid


class RequestIDMiddleware:
    INCOMING_HEADER = "HTTP_X_REQUEST_ID"
    RESPONSE_HEADER = "X-Request-Id"

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request_id = request.META.get(self.INCOMING_HEADER) or uuid.uuid4().hex
        request.request_id = request_id
        response = self.get_response(request)
        response[self.RESPONSE_HEADER] = request_id
        return response
