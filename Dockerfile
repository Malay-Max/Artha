FROM python:3.12-slim

WORKDIR /app

ENV PYTHONPATH=/app

COPY . .

RUN pip install --no-cache-dir .

RUN mkdir -p /data

EXPOSE 8000

CMD ["python", "-m", "artha.server"]
