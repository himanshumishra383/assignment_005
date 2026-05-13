#!/usr/bin/env bash
set -e

CLUSTER="ai-qa-cluster"
SERVICE="ai-qa-service"
TASK_FAMILY="ai-qa-task"
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
REGION=${AWS_REGION:-us-east-1}
IMAGE_TAG=${IMAGE_TAG:-$(git rev-parse --short HEAD)}

echo "Deploying image tag: $IMAGE_TAG"

TASK_DEF=$(aws ecs describe-task-definition --task-definition $TASK_FAMILY --query taskDefinition)

NEW_TASK_DEF=$(echo $TASK_DEF | python3 -c "
import json, sys, os
td = json.load(sys.stdin)
account_id = os.environ['ACCOUNT_ID']
region = os.environ.get('AWS_REGION', 'us-east-1')
image_tag = os.environ['IMAGE_TAG']
for c in td['containerDefinitions']:
    if c['name'] == 'backend':
        c['image'] = f'{account_id}.dkr.ecr.{region}.amazonaws.com/ai-qa-backend:{image_tag}'
    elif c['name'] == 'frontend':
        c['image'] = f'{account_id}.dkr.ecr.{region}.amazonaws.com/ai-qa-frontend:{image_tag}'
for key in ['taskDefinitionArn','revision','status','requiresAttributes','compatibilities','registeredAt','registeredBy']:
    td.pop(key, None)
print(json.dumps(td))
")

NEW_REVISION=$(aws ecs register-task-definition \
  --cli-input-json "$NEW_TASK_DEF" \
  --query 'taskDefinition.taskDefinitionArn' \
  --output text)

echo "Registered: $NEW_REVISION"

aws ecs update-service \
  --cluster $CLUSTER \
  --service $SERVICE \
  --task-definition $NEW_REVISION \
  --force-new-deployment

echo "Waiting for deployment to stabilize..."
aws ecs wait services-stable --cluster $CLUSTER --services $SERVICE

echo "Deployment complete!"
