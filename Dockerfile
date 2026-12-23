FROM --platform=$BUILDPLATFORM node:22-bookworm-slim AS web
WORKDIR /src/web
COPY web/package.json web/package-lock.json ./
RUN npm ci --ignore-scripts
COPY web ./
RUN npm run build

FROM python:3.13-slim-bookworm
WORKDIR /app/server
COPY server/requirements.lock ./
RUN pip install --no-cache-dir --require-hashes -r requirements.lock
COPY server/mote ./mote
COPY catalogue /app/catalogue
COPY CHANGELOG.md /app/
COPY --from=web /src/web/dist /app/web/dist
ARG VERSION=0.0.0-dev
ENV MOTE_VERSION=$VERSION MOTE_STATE=/state MOTE_ETC=/etc/mote PYTHONPATH=/app/server PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN python -m mote.cli check
# The server's own user is set by Compose. This one is only for running the image by hand.
USER 10001
EXPOSE 8430
ENTRYPOINT ["python", "-m", "mote.cli"]
CMD ["serve"]
