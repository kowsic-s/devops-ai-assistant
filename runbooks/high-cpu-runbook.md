# High CPU Runbook

## When to use
When CPU on any EC2 instance or pod exceeds 80% for more than 10 minutes.

## Steps
1. Check CloudWatch logs for the affected service
2. Check if database connections exceed 80
3. Restart the connection pool:
   kubectl rollout restart deployment/service-name -n production
4. If CPU still high after 10 minutes, scale up the deployment:
   kubectl scale deployment/service-name --replicas=3 -n production
5. If not resolved in 15 minutes, page the on-call engineer
6. Document the incident in Confluence under Incidents 2026

## Contact
On-call engineer: check PagerDuty
DBA team: dba-team@company.com