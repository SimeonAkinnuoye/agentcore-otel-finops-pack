module "agentcore" {
  source = "../modules/agentcore-platform"

  project_name               = var.project_name
  aws_region                 = var.aws_region
  model_id                   = var.model_id
  deploy_runtime             = var.deploy_runtime
  ecr_force_delete           = var.ecr_force_delete
  restrict_to_vpc_id         = var.restrict_to_vpc_id
  enable_alarms              = var.enable_alarms
  alarm_sns_topic_arn        = var.alarm_sns_topic_arn
  dynamodb_pitr_enabled      = var.dynamodb_pitr_enabled
  disable_adot_observability = var.disable_adot_observability
  otel_exporter_endpoint     = var.otel_exporter_endpoint

  alarm_lambda_function_names = [
    aws_lambda_function.inventory_api.function_name,
    aws_lambda_function.shipping_api.function_name,
    aws_lambda_function.supplier_api.function_name,
  ]

  gateway_targets = {
    inventory = {
      lambda_arn  = aws_lambda_function.inventory_api.arn
      tool_name   = "check_inventory"
      description = "Returns stock count, warehouse location, and reorder status for a SKU."
      properties = [
        {
          name        = "sku"
          type        = "string"
          description = "Product SKU identifier."
          required    = true
        }
      ]
    }

    shipping = {
      lambda_arn  = aws_lambda_function.shipping_api.arn
      tool_name   = "track_shipment"
      description = "Returns carrier, status, and estimated delivery date for a shipment tracking ID."
      properties = [
        {
          name        = "tracking_id"
          type        = "string"
          description = "Shipment tracking identifier."
          required    = true
        }
      ]
    }

    supplier = {
      lambda_arn  = aws_lambda_function.supplier_api.arn
      tool_name   = "lookup_supplier"
      description = "Returns lead time, reliability score, and status for a supplier. Read-only — mutation parameters are rejected."
      properties = [
        {
          name        = "supplier_id"
          type        = "string"
          description = "Supplier identifier."
          required    = true
        }
      ]
    }
  }
}
