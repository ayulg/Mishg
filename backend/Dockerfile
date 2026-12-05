# syntax=docker/dockerfile:1.6
FROM python:3.12-slim
WORKDIR /srv
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./backend/app
COPY backend/security ./backend/security
RUN --mount=type=bind,target=/context \
		mkdir -p /srv/triage /srv/ai /srv/data /srv/shared && \
		for name in triage ai data shared; do \
			if [ -d "/context/$name" ]; then cp -a "/context/$name/." "/srv/$name/"; fi; \
		done
WORKDIR /srv/backend
# one worker, no access log (access logs hold IPs)
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000","--workers","1","--no-access-log"]
