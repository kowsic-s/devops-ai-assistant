# Deployment Failed Runbook

## When to use
When a Jenkins or GitHub Actions pipeline fails on the deploy stage.

## Common causes
- Image pull error: wrong tag or ECR auth expired
- Insufficient cluster resources: not enough CPU or memory on nodes
- Config error: invalid yaml or missing secrets

## Steps
1. Check pipeline logs for the exact error message
2. If image pull error:
   aws ecr get-login-password --region ap-south-1 | docker login --username AWS --password-stdin account.dkr.ecr.ap-south-1.amazonaws.com
3. If insufficient resources:
   kubectl describe nodes to check available capacity
4. If config error: validate yaml with kubectl apply --dry-run=client -f deployment.yaml
5. Re-trigger the pipeline after fix

## Escalation
If deployment fails 3 times in a row, freeze all deployments and notify the team lead.