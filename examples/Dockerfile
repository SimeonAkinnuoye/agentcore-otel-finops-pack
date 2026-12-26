# syntax=docker/dockerfile:1
FROM python:3.12-slim

# Non-root user required by AgentCore Runtime V2.
RUN useradd -u 10001 -m -s /bin/sh appuser \
    && mkdir -p /tmp \
    && chown 10001:10001 /tmp

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY shared/         ./shared/
COPY strands-agent/  ./strands-agent/
COPY langgraph-agent/ ./langgraph-agent/
COPY entrypoint.sh   ./entrypoint.sh

RUN chmod +x ./entrypoint.sh

USER 10001
ENV HOME=/tmp
ENV AGENT_FRAMEWORK=strands
ENV DISABLE_ADOT_OBSERVABILITY=true

EXPOSE 8080

ENTRYPOINT ["./entrypoint.sh"]
