# Pod CrashLoopBackOff Runbook

## When to use
When a pod enters CrashLoopBackOff status in any namespace.

## Common causes
- OOMKilled: pod exceeded memory limit
- Application error on startup: missing env vars or config
- Liveness probe failing: app taking too long to start

## Steps
1. Get pod logs:
   kubectl logs pod-name -n namespace --previous
2. If OOMKilled: increase memory limit in deployment yaml
3. If missing config: check ConfigMap and Secrets are mounted correctly
4. If liveness probe: increase initialDelaySeconds in deployment spec
5. After fix apply changes:
   kubectl apply -f deployment.yaml

## Memory limits by service
- payment-service: 512Mi limit, 256Mi request
- auth-service: 256Mi limit, 128Mi request
- api-gateway: 512Mi limit, 256Mi request