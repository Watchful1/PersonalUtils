FROM python:3.15-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY personal_utils personal_utils
COPY accounts.txt .

ENV PYTHONUNBUFFERED=1
USER nobody
ENTRYPOINT ["python", "-m", "personal_utils"]
