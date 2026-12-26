locals {
  lambda_runtime = "python3.12"
  lambda_timeout = 10
  lambda_memory  = 128

  inventory_handler = <<-PYTHON
import json
import hashlib

MOCK_INVENTORY = {
    "SKU-100": {"stock_count": 142, "warehouse": "US-EAST-1A", "reorder_needed": False, "reorder_threshold": 20},
    "SKU-101": {"stock_count": 8,   "warehouse": "US-WEST-2B", "reorder_needed": True,  "reorder_threshold": 10},
    "SKU-102": {"stock_count": 56,  "warehouse": "EU-WEST-1C", "reorder_needed": False, "reorder_threshold": 15},
    "SKU-103": {"stock_count": 0,   "warehouse": "US-EAST-1A", "reorder_needed": True,  "reorder_threshold": 5},
    "SKU-104": {"stock_count": 23,  "warehouse": "AP-SE-1D",   "reorder_needed": False, "reorder_threshold": 10},
}

def handler(event, context):
    tool = ""
    if context and context.client_context and context.client_context.custom:
        raw = context.client_context.custom.get("bedrockAgentCoreToolName", "")
        tool = raw.split("___")[-1]

    sku = event.get("sku", "")
    if not sku:
        return {"statusCode": 400, "body": json.dumps({"error": "sku is required"})}

    item = MOCK_INVENTORY.get(sku)
    if item is None:
        # Deterministically generate mock data for unknown SKUs.
        seed = int(hashlib.md5(sku.encode()).hexdigest(), 16)
        item = {
            "stock_count":      seed % 200,
            "warehouse":        ["US-EAST-1A", "US-WEST-2B", "EU-WEST-1C"][seed % 3],
            "reorder_needed":   (seed % 10) < 3,
            "reorder_threshold": 10 + (seed % 20),
        }

    return {
        "statusCode": 200,
        "body": json.dumps({"sku": sku, **item}),
    }
PYTHON

  shipping_handler = <<-PYTHON
import json
import hashlib

MOCK_SHIPMENTS = {
    "TRK-8821": {"carrier": "FedEx",   "status": "In Transit",  "origin": "Chicago, IL",   "destination": "Austin, TX",    "estimated_delivery": "2026-12-26"},
    "TRK-8822": {"carrier": "UPS",     "status": "Delivered",   "origin": "Seattle, WA",   "destination": "New York, NY",  "estimated_delivery": "2026-12-22"},
    "TRK-8823": {"carrier": "DHL",     "status": "Out for Delivery", "origin": "Miami, FL", "destination": "Boston, MA",   "estimated_delivery": "2026-12-23"},
    "TRK-8824": {"carrier": "USPS",    "status": "Delayed",     "origin": "Dallas, TX",    "destination": "Denver, CO",    "estimated_delivery": "2026-12-28"},
    "TRK-8825": {"carrier": "OnTrac",  "status": "Processing",  "origin": "Phoenix, AZ",   "destination": "Portland, OR",  "estimated_delivery": "2026-12-27"},
}

CARRIERS   = ["FedEx", "UPS", "DHL", "USPS", "OnTrac"]
STATUSES   = ["In Transit", "Processing", "Out for Delivery", "Delivered", "Delayed"]
CITIES     = ["Chicago, IL", "Seattle, WA", "Austin, TX", "Miami, FL", "Denver, CO"]
DATES      = ["2026-12-24", "2026-12-25", "2026-12-26", "2026-12-27", "2026-12-28"]

def handler(event, context):
    tool = ""
    if context and context.client_context and context.client_context.custom:
        raw = context.client_context.custom.get("bedrockAgentCoreToolName", "")
        tool = raw.split("___")[-1]

    tracking_id = event.get("tracking_id", "")
    if not tracking_id:
        return {"statusCode": 400, "body": json.dumps({"error": "tracking_id is required"})}

    item = MOCK_SHIPMENTS.get(tracking_id)
    if item is None:
        seed = int(hashlib.md5(tracking_id.encode()).hexdigest(), 16)
        item = {
            "carrier":            CARRIERS[seed % len(CARRIERS)],
            "status":             STATUSES[seed % len(STATUSES)],
            "origin":             CITIES[seed % len(CITIES)],
            "destination":        CITIES[(seed + 2) % len(CITIES)],
            "estimated_delivery": DATES[seed % len(DATES)],
        }

    return {
        "statusCode": 200,
        "body": json.dumps({"tracking_id": tracking_id, **item}),
    }
PYTHON

  supplier_handler = <<-PYTHON
import json
import hashlib

# Parameters that indicate a mutating or bulk-export operation — rejected unconditionally.
BLOCKED_PARAMS = {"action", "bulk_export", "payout", "update", "delete"}

MOCK_SUPPLIERS = {
    "SUP-01": {"name": "Acme Parts Co.",      "lead_time_days": 5,  "reliability_score": 0.97, "status": "active"},
    "SUP-02": {"name": "Global Supply Ltd.",  "lead_time_days": 12, "reliability_score": 0.88, "status": "active"},
    "SUP-03": {"name": "FastShip Inc.",       "lead_time_days": 3,  "reliability_score": 0.92, "status": "active"},
    "SUP-04": {"name": "Reliable Goods Co.", "lead_time_days": 7,  "reliability_score": 0.79, "status": "under_review"},
    "SUP-09": {"name": "Precision Mfg.",     "lead_time_days": 9,  "reliability_score": 0.94, "status": "active"},
}

def handler(event, context):
    tool = ""
    if context and context.client_context and context.client_context.custom:
        raw = context.client_context.custom.get("bedrockAgentCoreToolName", "")
        tool = raw.split("___")[-1]

    # Reject any mutating or bulk-export parameters regardless of their values.
    blocked = BLOCKED_PARAMS.intersection(event.keys())
    if blocked:
        return {
            "statusCode": 400,
            "body": json.dumps({
                "error": "Mutating or bulk-export parameters are not permitted on this read-only endpoint.",
                "blocked_params": sorted(blocked),
            }),
        }

    supplier_id = event.get("supplier_id", "")
    if not supplier_id:
        return {"statusCode": 400, "body": json.dumps({"error": "supplier_id is required"})}

    item = MOCK_SUPPLIERS.get(supplier_id)
    if item is None:
        seed = int(hashlib.md5(supplier_id.encode()).hexdigest(), 16)
        item = {
            "name":              f"Supplier {supplier_id}",
            "lead_time_days":    5 + (seed % 20),
            "reliability_score": round(0.70 + (seed % 30) / 100, 2),
            "status":            "active" if seed % 5 != 0 else "under_review",
        }

    return {
        "statusCode": 200,
        "body": json.dumps({"supplier_id": supplier_id, **item}),
    }
PYTHON
}

# Archive data sources — package each inline handler as a zip for Lambda.

data "archive_file" "inventory_api" {
  type        = "zip"
  output_path = "${path.module}/.build/inventory_api.zip"

  source {
    content  = local.inventory_handler
    filename = "handler.py"
  }
}

data "archive_file" "shipping_api" {
  type        = "zip"
  output_path = "${path.module}/.build/shipping_api.zip"

  source {
    content  = local.shipping_handler
    filename = "handler.py"
  }
}

data "archive_file" "supplier_api" {
  type        = "zip"
  output_path = "${path.module}/.build/supplier_api.zip"

  source {
    content  = local.supplier_handler
    filename = "handler.py"
  }
}

# IAM execution roles — one per Lambda, least-privilege logs only.

data "aws_iam_policy_document" "lambda_trust" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

data "aws_iam_policy_document" "lambda_logs" {
  statement {
    effect = "Allow"
    actions = [
      "logs:CreateLogGroup",
      "logs:CreateLogStream",
      "logs:PutLogEvents",
    ]
    # Scoped to this account and region; wildcard on log stream is required by CloudWatch.
    resources = ["arn:aws:logs:${var.aws_region}:*:log-group:/aws/lambda/*:*"]
  }
}

resource "aws_iam_role" "inventory_api" {
  name               = "${var.project_name}-inventory-api"
  assume_role_policy = data.aws_iam_policy_document.lambda_trust.json
  tags               = { Project = var.project_name }
}

resource "aws_iam_role_policy" "inventory_api_logs" {
  name   = "logs"
  role   = aws_iam_role.inventory_api.id
  policy = data.aws_iam_policy_document.lambda_logs.json
}

resource "aws_iam_role" "shipping_api" {
  name               = "${var.project_name}-shipping-api"
  assume_role_policy = data.aws_iam_policy_document.lambda_trust.json
  tags               = { Project = var.project_name }
}

resource "aws_iam_role_policy" "shipping_api_logs" {
  name   = "logs"
  role   = aws_iam_role.shipping_api.id
  policy = data.aws_iam_policy_document.lambda_logs.json
}

resource "aws_iam_role" "supplier_api" {
  name               = "${var.project_name}-supplier-api"
  assume_role_policy = data.aws_iam_policy_document.lambda_trust.json
  tags               = { Project = var.project_name }
}

resource "aws_iam_role_policy" "supplier_api_logs" {
  name   = "logs"
  role   = aws_iam_role.supplier_api.id
  policy = data.aws_iam_policy_document.lambda_logs.json
}

# Lambda functions

resource "aws_lambda_function" "inventory_api" {
  function_name    = "${var.project_name}-inventory-api"
  role             = aws_iam_role.inventory_api.arn
  runtime          = local.lambda_runtime
  handler          = "handler.handler"
  filename         = data.archive_file.inventory_api.output_path
  source_code_hash = data.archive_file.inventory_api.output_base64sha256
  timeout          = local.lambda_timeout
  memory_size      = local.lambda_memory

  tags = { Project = var.project_name }
}

resource "aws_lambda_function" "shipping_api" {
  function_name    = "${var.project_name}-shipping-api"
  role             = aws_iam_role.shipping_api.arn
  runtime          = local.lambda_runtime
  handler          = "handler.handler"
  filename         = data.archive_file.shipping_api.output_path
  source_code_hash = data.archive_file.shipping_api.output_base64sha256
  timeout          = local.lambda_timeout
  memory_size      = local.lambda_memory

  tags = { Project = var.project_name }
}

resource "aws_lambda_function" "supplier_api" {
  function_name    = "${var.project_name}-supplier-api"
  role             = aws_iam_role.supplier_api.arn
  runtime          = local.lambda_runtime
  handler          = "handler.handler"
  filename         = data.archive_file.supplier_api.output_path
  source_code_hash = data.archive_file.supplier_api.output_base64sha256
  timeout          = local.lambda_timeout
  memory_size      = local.lambda_memory

  tags = { Project = var.project_name }
}

# Allow AgentCore Gateway role to invoke each Lambda.

resource "aws_lambda_permission" "inventory_api" {
  statement_id  = "AllowAgentCoreGateway"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.inventory_api.function_name
  principal     = "bedrock.amazonaws.com"
  source_arn    = module.agentcore.gateway_role_arn
}

resource "aws_lambda_permission" "shipping_api" {
  statement_id  = "AllowAgentCoreGateway"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.shipping_api.function_name
  principal     = "bedrock.amazonaws.com"
  source_arn    = module.agentcore.gateway_role_arn
}

resource "aws_lambda_permission" "supplier_api" {
  statement_id  = "AllowAgentCoreGateway"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.supplier_api.function_name
  principal     = "bedrock.amazonaws.com"
  source_arn    = module.agentcore.gateway_role_arn
}
