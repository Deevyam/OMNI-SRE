"""
Omni-SRE — Demo Incident Simulator
Generates realistic infrastructure failures for hackathon demonstration.
"""
import random
from datetime import datetime

DEMO_SCENARIOS = [
    {
        "id": "demo-oom-001",
        "title": "OOM Kill on Payment Gateway",
        "service_name": "payment-gateway",
        "logs": """2026-02-28T12:30:15.234Z [ERROR] payment-gateway-pod-7d8f9a | Container killed by OOM
2026-02-28T12:30:15.235Z [ERROR] kubernetes | Pod payment-gateway-7d8f9a-bx4kz OOMKilled
2026-02-28T12:30:14.892Z [WARN]  payment-gateway | Memory usage at 98.7% (1948Mi / 2048Mi limit)
2026-02-28T12:30:13.445Z [WARN]  payment-gateway | GC overhead limit exceeded - heap space exhausted
2026-02-28T12:30:12.110Z [INFO]  payment-gateway | Processing batch payment reconciliation job
2026-02-28T12:30:11.003Z [INFO]  payment-gateway | Loading 847,293 transaction records into memory
2026-02-28T12:30:10.557Z [DEBUG] payment-gateway | DB connection pool: 48/50 active connections
2026-02-28T12:29:55.201Z [INFO]  payment-gateway | Starting daily reconciliation cron: batch_size=ALL
Traceback (most recent call last):
  File "/app/services/reconciliation.py", line 142, in process_batch
    transactions = self.db.fetch_all("SELECT * FROM transactions WHERE date = %s", [today])
  File "/app/db/pool.py", line 89, in fetch_all
    results = cursor.fetchall()
MemoryError: Unable to allocate 1.2 GiB for array of shape (847293, 156)

kubernetes event: Pod payment-gateway-7d8f9a-bx4kz exceeded memory limit (2Gi)
kubernetes event: Killing container with id docker://a4f8c2 for exceeding memory limits
kubernetes event: Pod restarting (restart count: 3, back-off: 5m0s)""",
    },
    {
        "id": "demo-latency-002",
        "title": "API Latency Spike on Auth Service",
        "service_name": "auth-service",
        "logs": """2026-02-28T12:25:03.901Z [ERROR] auth-service | Request timeout after 30000ms: POST /api/v2/oauth/token
2026-02-28T12:25:03.455Z [WARN]  auth-service | Slow query detected: 28.7s SELECT * FROM sessions WHERE token_hash = $1
2026-02-28T12:25:02.112Z [WARN]  nginx-ingress | upstream timed out (110: Connection timed out) for /api/v2/oauth/token
2026-02-28T12:24:58.667Z [WARN]  auth-service | Connection pool exhausted: 100/100 connections in use
2026-02-28T12:24:55.334Z [INFO]  auth-service | Waiting for available connection... queue depth: 247
2026-02-28T12:24:50.001Z [WARN]  postgres-primary | Too many connections: max_connections=100, active=100
2026-02-28T12:24:45.889Z [INFO]  auth-service | Active sessions table size: 12.4GB (no vacuum since 2026-01-15)
2026-02-28T12:24:40.223Z [DEBUG] auth-service | Missing index on sessions.token_hash column
2026-02-28T12:20:00.001Z [INFO]  cron-scheduler | Triggered: hourly_session_cleanup (skipped - previous run still active)

Stack trace:
psycopg2.pool.PoolError: connection pool exhausted
  File "/app/auth/token_handler.py", line 67, in validate_token
    conn = self.pool.getconn(timeout=5)
  File "/app/auth/token_handler.py", line 72, in validate_token
    cursor.execute("SELECT * FROM sessions WHERE token_hash = %s", [token_hash])
TimeoutError: Query exceeded 30s timeout

Alert: P99 latency > 5000ms for auth-service (current: 28,700ms)
Alert: Error rate > 15% for auth-service (current: 34.2%)""",
    },
    {
        "id": "demo-crash-003",
        "title": "Cascading Failure in Microservice Mesh",
        "service_name": "order-service",
        "logs": """2026-02-28T12:35:22.789Z [FATAL] order-service | Unhandled exception in request pipeline
2026-02-28T12:35:22.788Z [ERROR] order-service | CircuitBreaker OPEN for inventory-service (failures: 15/15)
2026-02-28T12:35:20.445Z [ERROR] inventory-service | Connection refused: tcp://redis-cluster:6379
2026-02-28T12:35:19.233Z [FATAL] redis-cluster | CLUSTERDOWN The cluster is down
2026-02-28T12:35:18.001Z [ERROR] redis-node-3 | MASTER aborted replication: node timeout exceeded 15000ms
2026-02-28T12:35:15.667Z [WARN]  redis-node-3 | Disk usage 99.2% on /data/redis - AOF rewrite failed
2026-02-28T12:35:10.334Z [WARN]  redis-node-1 | Cluster node redis-node-3 marked as PFAIL
2026-02-28T12:35:05.112Z [INFO]  redis-node-1 | Cluster node redis-node-3 marked as FAIL
2026-02-28T12:34:50.890Z [WARN]  order-service | Fallback cache miss for product_catalog_v2
2026-02-28T12:34:45.556Z [ERROR] notification-service | Failed to publish order.created event to message queue
2026-02-28T12:34:40.223Z [ERROR] message-queue | Broker connection lost: rabbitmq://mq-cluster:5672

Traceback (most recent call last):
  File "/app/handlers/order_handler.py", line 34, in create_order
    inventory = await self.inventory_client.check_stock(items)
  File "/app/clients/inventory.py", line 56, in check_stock
    cached = await self.redis.get(f"stock:{item_id}")
redis.exceptions.ConnectionError: Error connecting to redis-cluster:6379. Connection refused.

During handling of the above exception, another exception occurred:
  File "/app/handlers/order_handler.py", line 41, in create_order
    raise ServiceUnavailableError("Inventory service circuit breaker is OPEN")

Kubernetes events:
- Pod order-service-abc123: CrashLoopBackOff (restarts: 7)
- Pod inventory-service-def456: Running but unhealthy (readiness probe failing)
- StatefulSet redis-cluster: 2/3 pods ready""",
    },
    {
        "id": "demo-oom-repeat-004",
        "title": "OOM Kill — Billing Microservice (Similar Pattern)",
        "service_name": "billing-service",
        "logs": """2026-03-01T09:14:33.112Z [ERROR] billing-service-pod-4c2e7b | Container killed by OOM
2026-03-01T09:14:33.113Z [ERROR] kubernetes | Pod billing-service-4c2e7b-mz9pk OOMKilled (exit code 137)
2026-03-01T09:14:32.876Z [WARN]  billing-service | Memory usage at 99.1% (4045Mi / 4096Mi limit)
2026-03-01T09:14:31.221Z [WARN]  billing-service | GC overhead limit exceeded — java.lang.OutOfMemoryError: Java heap space
2026-03-01T09:14:30.003Z [INFO]  billing-service | Generating end-of-month invoice batch for 2,341,067 customer accounts
2026-03-01T09:14:29.445Z [INFO]  billing-service | Loading full invoice history with line items into memory
2026-03-01T09:14:28.112Z [DEBUG] billing-service | JVM heap: -Xmx3584m, current usage: 3571m
2026-03-01T09:14:25.667Z [INFO]  billing-service | DB query: SELECT c.*, i.*, li.* FROM customers c JOIN invoices i ON c.id = i.customer_id JOIN line_items li ON i.id = li.invoice_id WHERE i.billing_period = '2026-03'
2026-03-01T09:14:20.001Z [INFO]  cron-scheduler | Triggered: monthly_invoice_generation batch_size=ALL
2026-03-01T09:13:55.334Z [DEBUG] billing-service | DB connection pool: 45/50 active connections
2026-03-01T09:13:50.889Z [INFO]  billing-service | Previous month invoice count: 2,128,445 (took 4.7GB RSS)

Traceback (most recent call last):
  File "/app/billing/invoice_generator.py", line 203, in generate_batch
    all_invoices = self.db.fetch_all(query, [billing_period])
  File "/app/db/connection.py", line 91, in fetch_all
    rows = cursor.fetchall()
MemoryError: Unable to allocate 3.8 GiB for result set of shape (2341067, 289)

kubernetes event: Pod billing-service-4c2e7b-mz9pk exceeded memory limit (4Gi)
kubernetes event: Container OOMKilled — last state: terminated with exit code 137
kubernetes event: Pod restarting (restart count: 2, back-off: 40s)
Alert: billing-service error rate > 25% (current: 100%)
Alert: Monthly invoice generation SLA breach — ETA exceeded by 47 minutes""",
    },
    {
        "id": "demo-security-005",
        "title": "SSL Certificate Expiry + Suspicious Access",
        "service_name": "api-gateway",
        "logs": """2026-03-01T03:00:01.445Z [CRITICAL] api-gateway | TLS handshake failure: certificate has expired
2026-03-01T03:00:01.446Z [ERROR] api-gateway | x509: certificate signed by unknown authority (expired 2026-02-28T23:59:59Z)
2026-03-01T03:00:00.889Z [ERROR] nginx-ingress | SSL_do_handshake() failed for *.payments.acme.io — SSL_ERROR_SSL
2026-03-01T02:59:58.112Z [WARN]  cert-manager | Certificate payments-tls in namespace prod EXPIRED since 2026-02-28T23:59:59Z
2026-03-01T02:59:57.667Z [WARN]  cert-manager | Auto-renewal FAILED: ACME challenge DNS-01 timed out (dns provider: cloudflare)
2026-03-01T02:55:00.001Z [ERROR] cert-manager | Retry 3/3 failed for certificate renewal: payments-tls
2026-03-01T02:50:30.334Z [INFO]  cert-manager | Attempting certificate renewal for payments-tls (expires in 3h29m)
2026-03-01T03:01:12.778Z [WARN]  waf-module | Anomaly score 47 for IP 185.233.xx.xx — SQL injection attempt on /api/v1/search?q=1'+OR+'1'='1
2026-03-01T03:01:15.223Z [WARN]  waf-module | Anomaly score 62 for IP 185.233.xx.xx — Path traversal attempt: /api/v1/files/../../../etc/passwd
2026-03-01T03:01:18.556Z [CRITICAL] waf-module | Anomaly score 89 for IP 185.233.xx.xx — Repeated privilege escalation attempts on /admin/users
2026-03-01T03:01:20.111Z [ERROR] auth-service | Failed login attempt #47 from IP 185.233.xx.xx — brute force threshold exceeded
2026-03-01T03:01:22.889Z [WARN]  rate-limiter | IP 185.233.xx.xx exceeded 500 req/min threshold on /api/v1/*

Stack trace:
ssl.SSLCertVerificationError: [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: certificate has expired (_ssl.c:1131)
  File "/app/gateway/tls_handler.py", line 45, in handle_request
    ctx = ssl.create_default_context(cafile=self.cert_path)

Alert: CRITICAL — payments.acme.io SSL certificate EXPIRED
Alert: WAF — Potential attack from 185.233.xx.xx (89 anomaly score)
Alert: Auth — Brute force detected from 185.233.xx.xx (47 failed attempts)
Alert: All HTTPS traffic to *.payments.acme.io returning 502 Bad Gateway""",
    },
]


def get_demo_scenario(scenario_id: str = None) -> dict:
    """Get a specific demo scenario or a random one"""
    if scenario_id:
        for s in DEMO_SCENARIOS:
            if s["id"] == scenario_id:
                return s
    return random.choice(DEMO_SCENARIOS)


def get_all_scenarios() -> list[dict]:
    """Return all available demo scenarios"""
    return [
        {"id": s["id"], "title": s["title"], "service_name": s["service_name"]}
        for s in DEMO_SCENARIOS
    ]
