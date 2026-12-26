"""Generate docs/images/architecture.png for agentcore-otel-finops-pack."""

from diagrams import Cluster, Diagram, Edge
from diagrams.aws.compute import ECR, Lambda
from diagrams.aws.database import Dynamodb
from diagrams.aws.management import Cloudwatch
from diagrams.aws.ml import Bedrock
from diagrams.aws.security import Cognito, SecretsManager
from diagrams.onprem.client import Client
from diagrams.onprem.monitoring import Grafana, Prometheus
from diagrams.onprem.tracing import Tempo
from diagrams.programming.language import Python

graph_attr = {
    "fontsize": "18",
    "pad": "0.5",
    "splines": "ortho",
    "nodesep": "0.7",
    "ranksep": "0.9",
}

with Diagram(
    "agentcore-otel-finops-pack — AWS Production & OTel FinOps Architecture",
    filename="docs/images/architecture",
    outformat="png",
    show=False,
    direction="LR",
    graph_attr=graph_attr,
):
    user = Client("Caller / CLI\n(invoke.py / pytest)")

    with Cluster("AWS Serverless Platform (Terraform Module: modules/agentcore-platform)"):
        cognito = Cognito("Cognito M2M\n(OAuth2 JWT)")
        secrets = SecretsManager("Secrets Manager\n(Client Secret)")
        ecr = ECR("ECR (arm64)\nDual-Agent Image")
        nova = Bedrock("Amazon Nova Lite\n(amazon.nova-lite-v1:0)")
        ddb = Dynamodb("DynamoDB Sessions\n(Optimistic Lock + TTL)")
        cw = Cloudwatch("CloudWatch GenAI\n& X-Ray (3d logs)")

        with Cluster("AgentCore Runtime V2 (HTTP :8080)"):
            runtime = Python("Strands / LangGraph\nBedrockAgentCoreApp\n+ AgentCore Memory (7d)")

        with Cluster("AgentCore Gateway (Streamable HTTP MCP)"):
            gateway = Bedrock("MCP Gateway\n(CUSTOM_JWT)")

        with Cluster("Domain Tool Backends (Read-Only)"):
            inv = Lambda("inventory_api\ncheck_inventory")
            ship = Lambda("shipping_api\ntrack_shipment")
            sup = Lambda("supplier_api\nlookup_supplier")

    with Cluster("Local / Self-Hosted Observability (Docker Compose)"):
        otel = Python("OTel Collector 0.167.0\n(OTTL PII Mask\n+ spanmetrics)")
        tempo = Tempo("Grafana Tempo\n(:3200 / :4317)")
        prom = Prometheus("Prometheus\n(:8888 / :8889)")
        graf = Grafana("Grafana FinOps\nUSD Cost / Tool Stats")

    # Flows
    user >> Edge(label="Invoke / JSON-RPC") >> runtime
    user >> Edge(label="Live MCP Tests", style="dashed") >> gateway
    ecr >> Edge(label="image", style="dashed") >> runtime

    runtime >> Edge(label="Get Secret") >> secrets
    runtime >> Edge(label="Fetch JWT") >> cognito
    runtime >> Edge(label="InvokeModel") >> nova
    runtime >> Edge(label="State (v++)") >> ddb
    runtime >> Edge(label="Bearer JWT + MCP") >> gateway

    gateway >> Edge(label="IAM") >> inv
    gateway >> Edge(label="IAM") >> ship
    gateway >> Edge(label="IAM") >> sup

    runtime >> Edge(label="ADOT mode\n(DISABLE_ADOT=false)", color="darkorange") >> cw
    runtime >> Edge(label="OTLP mode\n(DISABLE_ADOT=true)", color="steelblue") >> otel

    otel >> Edge(label="Traces") >> tempo
    otel >> Edge(label="Metrics") >> prom
    tempo >> graf
    prom >> graf
