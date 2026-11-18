FROM python:3.12-slim
WORKDIR /workspace
COPY pyproject.toml requirements.txt ./
COPY src ./src
RUN pip install --no-cache-dir .[voice]
ENV PORT=8080 PYTHONUNBUFFERED=1
CMD ["sh", "-c", "exec uvicorn motabhai.server:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1 --no-access-log --log-level warning --ws-max-size 150000"]

