FROM python:3.12-slim
WORKDIR /srv
RUN pip install --no-cache-dir uv==0.13.9
COPY --chown=1000:1000 pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY --chown=1000:1000 app app
COPY --chown=1000:1000 migrations migrations
COPY --chown=1000:1000 alembic.ini ./
USER 1000
CMD [".venv/bin/uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
