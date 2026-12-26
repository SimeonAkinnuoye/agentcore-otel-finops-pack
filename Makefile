AWS_REGION    ?= us-east-1
AWS_ACCOUNT_ID ?= $(shell aws sts get-caller-identity --query Account --output text 2>/dev/null)
ECR_REPO      ?= agentcore-otel-finops-pack
IMAGE_TAG     ?= latest
IMAGE_URI      = $(AWS_ACCOUNT_ID).dkr.ecr.$(AWS_REGION).amazonaws.com/$(ECR_REPO):$(IMAGE_TAG)

.PHONY: local-up local-demo local-down test \
        stage1-up build-push stage2-up \
        invoke-strands invoke-langgraph \
        test-security down

local-up:
	docker compose -f examples/local-stack/docker-compose.yml up -d

local-demo:
	python examples/mock-traffic.py

local-down:
	docker compose -f examples/local-stack/docker-compose.yml down

test:
	pip install -q -r tests/requirements.txt
	pytest tests/ -v

# Stage 1: create all infrastructure except the Runtime.
# AWS rejects Runtime creation if the ECR image does not exist yet.
stage1-up:
	terraform -chdir=terraform apply -auto-approve -var="deploy_runtime=false"

# Build the agent image for linux/amd64 and push to ECR.
build-push:
	aws ecr get-login-password --region $(AWS_REGION) \
	  | docker login --username AWS --password-stdin \
	    $(AWS_ACCOUNT_ID).dkr.ecr.$(AWS_REGION).amazonaws.com
	docker buildx build \
	  --platform linux/arm64 \
	  -f examples/Dockerfile \
	  examples/ \
	  --tag $(IMAGE_URI) \
	  --push

# Stage 2: create the Runtime now that the ECR image exists.
stage2-up:
	terraform -chdir=terraform apply -auto-approve -var="deploy_runtime=true"

invoke-strands:
	python examples/invoke.py --framework strands

invoke-langgraph:
	python examples/invoke.py --framework langgraph

# Live security tests require GATEWAY_URL and Cognito env vars to be set.
test-security:
	pip install -q -r tests/requirements.txt
	pytest tests/security/ -v --live-gateway

down:
	terraform -chdir=terraform destroy -auto-approve
