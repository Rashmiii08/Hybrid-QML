# Run Qureva AI on Render with Docker

The `deploy/qureva-render` branch packages the existing React build and
FastAPI server in one image. The service uses the original model, circuit,
and report files. The image builds without the `runs` folders, workbook,
credentials, or SQLite database.

## Local Docker verification

In PowerShell from the repository root, build and run with the existing
trusted `runs` folders mounted read-only.

```powershell
docker build --tag qureva-render:local .
$runs = (Resolve-Path .\runs).Path
docker run --rm --memory 512m --memory-swap 512m --publish 127.0.0.1:10000:10000 --mount "type=bind,source=$runs,target=/app/runs,readonly" qureva-render:local
```

Open [Qureva AI on localhost](http://127.0.0.1:10000). In a second window,
check the process and the available reports.

```powershell
Invoke-RestMethod http://127.0.0.1:10000/healthz
Invoke-RestMethod http://127.0.0.1:10000/api/health
```

`/healthz` checks process health without reading model bundles, research
reports, or SQLite. `/api/health` provides the existing report diagnostics.
The homepage and API share the same origin. A startup with an empty
`runs` directory serves the interface and reports missing files in the
affected feature views. The original Vite and FastAPI development commands
still support local account access. [Local web setup](qureva-web.md#windows-setup)

## Prepare the private artifact archive

From the original checkout, create a ZIP outside the repository with
`runs` as its top-level directory. Use the exact seven saved folders.

```powershell
$archive = Join-Path $env:TEMP "qureva-render-runs.zip"
Compress-Archive -LiteralPath .\runs -DestinationPath $archive
Get-FileHash -Algorithm SHA256 -LiteralPath $archive
```

Keep the archive in private storage you control. Use a direct HTTPS
download URL with read-only access. When you choose to configure Render,
enter the following as environment secrets.

| Name | Value |
|---|---|
| `QUREVA_ARTIFACT_URL` | A private direct HTTPS download URL, such as a presigned object URL |
| `QUREVA_ARTIFACT_SHA256` | The ZIP file's SHA-256 from `Get-FileHash` |
| `QUREVA_ARTIFACT_TOKEN` | Optional. A read-only bearer token if the storage endpoint uses bearer authentication |

The server checks the archive's digest before opening it. Extraction limits
file count and size and accepts the expected run folders with JSON, Joblib
and PNG files. The server reads the extracted reports and models from
private temporary storage outside the frontend directory. Only use
Joblib artifacts from this project that you trust. An expired URL or
incorrect SHA-256 fails startup with a message that omits access secrets.

Render can restart or spin down free services. Supply an access mechanism
that will work on the next startup as well. If you use a short-lived URL,
replace it in the service's secret settings when it expires. The service
fetches and verifies the archive on each process start. [Render free tier](https://render.com/docs/free)

## Configure Render when ready

1. Make the deployment branch available in your private GitHub repository.
   Connect it to Render and select the `deploy/qureva-render` branch and
   `render.yaml`. Creating a service can start its initial deployment.
2. Review the **Free** plan, **Docker** runtime and `/healthz` health path.
   The Blueprint turns off automatic redeploys on push. Set the artifact
   secrets before starting the service. [Render Blueprint reference](https://render.com/docs/blueprint-spec)
3. Keep `QUREVA_GUEST_ONLY=1` on the free service. This disables sign-in,
   registration, and assessment history in the public deployment. Guests
   can use the prediction, circuits, reliability, and research pages.
   Account and history endpoints stay available in local development.
   SQLite is local to the machine and a free Render filesystem is ephemeral.
4. Use the service's HTTPS URL. The server derives the canonical origin
   from Render's `RENDER_EXTERNAL_URL`. For a custom domain behind a
   managed TLS proxy, set `QUREVA_PUBLIC_ORIGIN` to the chosen HTTPS origin.
   The production server checks that host and uses the configured HTTPS
   scheme for existing origin checks and secure cookies. On localhost
   leave the public origin unset. [Render environment variables](https://render.com/docs/environment-variables)
5. Once the service is intentionally deployed, verify `/healthz`,
   `/api/health`, a fictional classical and QSVC assessment, both
   reliability examples, and the research and circuit pages. Check
   **Why this prediction?** on a Logistic Regression result. The explanation
   uses the existing trusted bundle and requires no additional dependencies,
   environment variables, or changes to the private archive.

## Memory and reproducibility

The Node stage builds the original frontend. The Python 3.12 stage
installs the inference and API packages and copies the build. SciPy is
pinned to the version required by the saved reliability export. The
container uses one non-root Uvicorn worker, binds to `0.0.0.0` at
`PORT` (default 10000), limits concurrent connections, and caps native
compute threads. It keeps up to two model bundles and four reports
in its caches. Numerical and quantum dependencies load on demand.
The model pipeline, preprocessing, validation rules and circuits are
the existing ones.

Use the 512 MiB memory limit in the local Docker command to reproduce
the container check. In the Python suite, `tests/test_render_deployment.py`
covers the production routes, the cold health probe, guest access,
HTTPS origin handling and archive verification.

The local container returned the same outputs as the original branch for
57 fictional predictions, nine circuits, and both reliability examples.
Its server process peaked at about **282 MiB RSS** during the check. The
workspace's rootless Docker daemon did not enforce the requested cgroup
limit, so this measurement describes that workload. Verify the real
memory limit and cold starts on Render when you deploy.
