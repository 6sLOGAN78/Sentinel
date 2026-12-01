# syntax=docker/dockerfile:1
FROM golang:1.26.11@sha256:4165ee6bf3b7811fd7b40373290405c83d0167dcb87ee5f29c427cdcef45ff8f AS build

ENV CGO_ENABLED=0 \
    GOTOOLCHAIN=local \
    GOFLAGS=-trimpath
WORKDIR /src/backend

COPY backend/go.mod backend/go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod go mod download

COPY backend/ ./
RUN --mount=type=cache,target=/go/pkg/mod \
    --mount=type=cache,target=/root/.cache/go-build \
    mkdir -p /out && \
    for service in ingest detector event-writer alert-writer query-api; do \
      go build -ldflags="-s -w" -o "/out/${service}" "./cmd/${service}" || exit 1; \
    done && \
    for tool in healthprobe pgmigrate chmigrate; do \
      go build -ldflags="-s -w" -o "/out/${tool}" "./tools/${tool}" || exit 1; \
    done && \
    test ! -e /src/backend/.env

FROM gcr.io/distroless/static:nonroot@sha256:8ce6dd87e9823c5b48dcfb2c8604714ccb351ce59607327bcc4957448da279b5

WORKDIR /app
COPY --from=build --chown=65532:65532 /out/ /app/
COPY --chown=65532:65532 config/rules.yaml /etc/sentinel/rules.yaml
USER 65532:65532
ENTRYPOINT ["/app/ingest"]
