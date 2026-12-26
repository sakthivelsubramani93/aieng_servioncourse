ARG BASE_IMAGE=python:3.12-slim
FROM ${BASE_IMAGE}
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
# dependencies first, so code changes reuse this layer
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
# copy only what the app needs (never "COPY . .")
COPY app ./app
COPY reliable_agent ./reliable_agent
RUN useradd --create-home --uid 10001 appuser
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','8000')+'/health',timeout=2)"
CMD ["python", "-m", "app"]
