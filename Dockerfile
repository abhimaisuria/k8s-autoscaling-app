# 1. Start from an official, small Linux image that already has Python
FROM python:3.13-slim

# 2. Python settings: don't write .pyc files, print logs immediately
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# 3. All following commands run inside the /app folder
WORKDIR /app

# 4. Install libraries first (Docker caches this step)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 5. Copy our code
COPY app/ ./app/

# 6. Security: run as a normal user, not root
RUN useradd --uid 10001 --gid 0 --no-create-home appuser
USER 10001

# 7. Document which port the app listens on
EXPOSE 8080

# 8. Start the app with gunicorn (production web server)
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "2", "--access-logfile", "-", "app.main:app"]