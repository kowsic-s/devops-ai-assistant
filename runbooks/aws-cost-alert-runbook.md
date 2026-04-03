# AWS Cost Alert Runbook

## When to use
When monthly AWS bill exceeds budget threshold or unexpected spike detected.

## Steps
1. Check Cost Explorer for the top spending services
2. Look for unused EC2 instances in stopped state older than 7 days — terminate them
3. Check for unattached EBS volumes: these cost money even when not attached
4. Check NAT Gateway data transfer — common surprise cost
5. Review RDS instances — downsize if CPU below 10% consistently
6. Check S3 storage classes — move old data to Glacier

## Quick wins
- Stop non-production instances outside business hours
- Use reserved instances for anything running 24/7
- Enable S3 intelligent tiering on buckets older than 30 days