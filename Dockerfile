FROM ghcr.io/astral-sh/uv:python3.14-trixie-slim
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev
COPY sales_agent sales_agent
ENV PATH="/app/.venv/bin:${PATH}"
USER nobody
EXPOSE 8000
CMD ["uvicorn", "sales_agent.web:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
