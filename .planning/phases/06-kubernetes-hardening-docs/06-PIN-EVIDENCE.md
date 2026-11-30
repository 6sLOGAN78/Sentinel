# Phase 6 pin evidence

Checked 2026-12-01. CONTEXT amendments govern; this file does not assert that scanners or builds pass. Execution must revalidate registry identity and checksums before changing pins. A mismatch or unavailable verification blocks that installation/update; never substitute a mutable tag. Existing upstream image pins stay identical to Compose.

| Component | Concrete approved target | Primary evidence and status |
|---|---|---|
| Go | toolchain go1.26.11; golang:1.26.11@sha256:4165ee6bf3b7811fd7b40373290405c83d0167dcb87ee5f29c427cdcef45ff8f | [Go download metadata](https://go.dev/dl/?mode=json&include=all) reconfirmed version; linux-amd64 archive checksum 9849f4e04ee35303714e34fbc3ac8ab44ea3e448a95aa182f91e3b9b79c710ec. Image digest verified in research 2026-11-22; current registry recheck unavailable. |
| Echo | github.com/labstack/echo/v4 v4.16.6 | [Official release](https://github.com/labstack/echo/releases/tag/v4.16.6) reconfirmed; module proxy/sumdb checks mandatory during go get. |
| brotli | github.com/andybalholm/brotli v1.2.7 | [Official release](https://github.com/andybalholm/brotli/releases/tag/v1.2.7) reconfirmed. |
| compress | github.com/klauspost/compress v1.20.2 | [Official release](https://github.com/klauspost/compress/releases/tag/v1.20.2) reconfirmed. |
| undici | 8.12.2, same major | [Upstream tagged package](https://raw.githubusercontent.com/nodejs/undici/v8.12.2/package.json) reconfirmed version; npm registry unavailable to planner. Recheck registry dist.integrity and engine compatibility before lockfile update. |
| zod | 4.6.6, same major | [Upstream tagged package](https://raw.githubusercontent.com/colinhacks/zod/v4.6.6/packages/zod/package.json) reconfirmed; npm integrity revalidation required. |
| certifi | 2026.10.18 | [PyPI release JSON](https://pypi.org/pypi/certifi/2026.10.18/json) reconfirmed owner certifi, not yanked; wheel sha256 73191c47aaa79da394e8fee2dbc2ec827432cab56311122c9e47abf79e390f62. |
| nginx | nginx:1.30.7-alpine@sha256:caf4e1e032a20f9c3c5e28fc7f25ffd768ad8677b4975c54193075997b3a97e3 | Research registry verification 2026-11-22 retained; current registry inaccessible. [Official Dockerfile](https://raw.githubusercontent.com/nginx/docker-nginx/master/stable/alpine/Dockerfile) now names 1.30.8; 1.30.7 is the approved remediation target, not a claim of latest or vulnerability-free. Rescan the pinned owned web image; unresolved blocking findings require remediation or explicit dated justified exception. |
| Node web builder | node:22.23.5-alpine@sha256:1314fb30ec37592d5845e5a160d522c0e680972aa534549940b8d73bde88481a | Approved D-11; research 2026-11-22 registry verification retained. Current Docker Hub recheck inaccessible; require imagetools digest match before use. |
| kind | v0.33.0; linux-amd64 sha256 aee6151561422756b764a4ae28e7f44cda5af5a9eead3cc9985112b1de8d8e0d | [Official release](https://github.com/kubernetes-sigs/kind/releases/tag/v0.33.0) reconfirmed; checksum retained from research. Downloaded bytes must match before chmod/install. |
| kind node | kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5 | Research release-note pin retained; registry unavailable during current check. |
| kubectl | v1.37.2; linux-amd64 sha256 c04487523e7aa7d1493f7808174c899db93d7a9cf57531420cd76b9bd415f8f4 | [Official checksum endpoint](https://dl.k8s.io/release/v1.37.2/bin/linux/amd64/kubectl.sha256), research 2026-11-22 verification retained; endpoint unavailable in current planner. Same minor as node. |
| govulncheck | golang.org/x/vuln/cmd/govulncheck@v1.10.0 | [Tagged official module](https://raw.githubusercontent.com/golang/vuln/v1.10.0/go.mod) reconfirmed; build default and integration source reachability scans with the upgraded Go toolchain. |
| pip-audit | 2.10.1 | [PyPI release metadata](https://pypi.org/pypi/pip-audit/2.10.1/json) reconfirmed PyPA source. Run isolated through pinned uvx, never mutate application lockfile for scanner installation. |
| Trivy | v0.76.2; Linux-64bit archive sha256 bc0fc726e017b8927a62b2d3531d7a84ee01769daf5c99ed866dced54089fdbf | [Official release](https://github.com/aquasecurity/trivy/releases/tag/v0.76.2) reconfirmed. Research checksum retained; checksum-list sha256 802e4ac1418ed967cd3c4b901f4f71ca00b7363ede67778665a22d9f13f58c83. No trivy-action or setup-trivy. |

The shell cannot resolve external hosts in this planning sandbox. Web access corroborated the releases above but could not retrieve Docker registry/npm metadata or binary checksum downloads. Retained digests are dated evidence, not fresh registry verification. No approved pin is invented or silently advanced. Plan 06-01/06-02/06-05/06-07 require successful primary verification before updates/installations; current vulnerabilities are evaluated at execution, including updated advisory databases.

## Execution recheck on 2026-12-01

- Go download metadata returned the recorded Linux amd64 archive checksum. The official module proxy returned the exact Go toolchain, Echo, brotli and compress versions. The Go client downloaded them with the public checksum database enabled and `go mod verify` passed.
- Docker Hub resolved the approved immutable `golang:1.26.11@sha256:4165ee6bf3b7811fd7b40373290405c83d0167dcb87ee5f29c427cdcef45ff8f` index. Its Linux manifests identify the official Docker Library Go 1.26.11 trixie build at revision `f66ba4e64dfbab452b77f8ae045428aacadc24a2`. The floating tag now resolves to `sha256:6e59e17a20f13c102e49d82dffab66d41cffe6c266b225d82794328aea859ab5`. The Dockerfile uses the approved immutable reference.
- Docker Hub returned the recorded nginx and Node index digests for the exact tags and resolved the approved kind node index by digest.
- The npm registry returned the exact identities and SHA-512 integrity values for undici and zod. The lockfile matches those values. undici requires Node 22.19.0 or later and the local web suite used Node 22.23.4.
- PyPI returned the recorded certifi wheel hash and source archive hash `b9995d97b64d0431a5af837d8ca8cd6238104d1f319f04bd93ea43124d6c861e`; both files were available and unyanked. Both hashes match the lock and requirements export.
- The upstream kind and kubectl checksum endpoints returned exactly the recorded checksums. Installation must still verify the downloaded binary bytes.

Package legitimacy: these are existing dependency upgrades or tools explicitly approved by D-04/D-06/D-11. The RESEARCH Package Legitimacy Audit supplies official origins. No new npm/pip/cargo library is introduced. Unexpected new packages or an unverified replacement must return to the legitimacy gate; do not add guessed names. No blanket exceptions are authorized.

Kubernetes API discovery: Context7 `/websites/kubernetes_io` confirmed [StatefulSet Parallel/pod-index](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/), [headless peer discovery](https://kubernetes.io/docs/reference/kubernetes-api/core/service-v1/) and [downward API label fieldRef](https://kubernetes.io/docs/concepts/workloads/pods/downward-api/). No new policy library is needed: use existing go.yaml.in/yaml/v3.
