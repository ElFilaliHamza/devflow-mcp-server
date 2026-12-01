FROM python:3.11-slim

WORKDIR /app

# Copy the entire project
COPY . .

# Install uv for dependency management
RUN pip install uv && uv sync --frozen

# Create data directory for persistent storage
RUN mkdir -p /data

# Expose MCP HTTP port
EXPOSE 8080

# Environment variables (DEVFLOW_AUTH_TOKEN must be provided at runtime)
ENV DEVFLOW_HOME=/data
ENV DEVFLOW_HOST=0.0.0.0
ENV DEVFLOW_PORT=8080

# Entry point
CMD ["uv", "run", "python", "-m", "devflow_mcp"]