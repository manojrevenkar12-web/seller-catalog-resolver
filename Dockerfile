FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
COPY configs ./configs
RUN pip install --no-cache-dir ".[service]"
ENV SCR_ROOT=/app
EXPOSE 8080
USER 10001
CMD ["uvicorn", "scr.service.app:app", "--host", "0.0.0.0", "--port", "8080"]
