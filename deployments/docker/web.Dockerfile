FROM node:22.23.5-alpine@sha256:1314fb30ec37592d5845e5a160d522c0e680972aa534549940b8d73bde88481a AS build

WORKDIR /src/web
COPY web/package.json web/package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY api/openapi.yaml /src/api/openapi.yaml
COPY web/ ./
RUN npm run build

FROM nginx:1.30.7-alpine@sha256:caf4e1e032a20f9c3c5e28fc7f25ffd768ad8677b4975c54193075997b3a97e3 AS runtime

# Signed Alpine 3.24 fixes for the libraries supplied by nginx.
RUN apk add --no-cache \
    'libcrypto3=3.5.9-r2' \
    'libssl3=3.5.9-r2' \
    'libxml2=2.13.9-r5'
COPY --chmod=644 deployments/proxy/nginx.conf /etc/nginx/nginx.conf
COPY --chmod=644 deployments/proxy/kubernetes.conf /etc/nginx/sentinel.conf
COPY --from=build --chown=101:101 /src/web/dist/ /usr/share/nginx/html/
USER 101:101
EXPOSE 8080
ENTRYPOINT ["nginx", "-g", "daemon off;"]
