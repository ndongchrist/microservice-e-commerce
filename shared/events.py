"""
Canonical event catalog for the platform's asynchronous message bus.

This module is the single source of truth for event NAMES and PAYLOAD SHAPES.
It's intentionally dependency-free and is currently used as documentation /
reference (services publish by Celery task name over RabbitMQ). Keeping the
contract in one place means producers and consumers agree on the schema.

Bus: RabbitMQ (Celery). Each event maps to a Celery task the owning worker
consumes; producers publish with `app.send_task(<task>, kwargs=<payload>)`.

────────────────────────────────────────────────────────────────────────────
Event             Publisher  Consumer (task)                       Payload
────────────────────────────────────────────────────────────────────────────
order.created     order      orders.tasks.process_order_created    {order_id,
                                                                     user_id,
                                                                     items[], total}
order.confirmed   order      (none yet — emitted for the catalog)  {order_id, user_id}
payment.succeeded payment    orders.tasks.on_payment_succeeded     {order_id,
                                                                     payment_id, amount}
payment.failed    payment    (none yet — emitted for the catalog)  {order_id,
                                                                     payment_id, reason}
────────────────────────────────────────────────────────────────────────────
`items` is a list of {product_id, quantity}.
"""

ORDER_CREATED = "order.created"
ORDER_CONFIRMED = "order.confirmed"
PAYMENT_SUCCEEDED = "payment.succeeded"
PAYMENT_FAILED = "payment.failed"
