# Reproducibility and Deployment (paper subsection — draft)

> Replace every [BRACKET] with your real evidence. Do not claim more than the evidence shows.

## Architecture
The system is a three-tier prototype: an Angular single-page UI, a PHP REST API
(`POST /predict`, `GET /health`), and a scikit-learn pipeline (recovered StandardScaler +
Random Forest, 100 trees) packaged as `model_bundle.joblib`. The browser sends the 12 raw
terrain inputs as JSON to `/api/predict`; nginx forwards the request to the PHP backend, which validates
it against the saved schema, applies the preprocessing, and returns the predicted cover type
with class probabilities.

## Technologies
Angular [VERSION] / Node 24, PHP 8.3 (Apache), scikit-learn 1.9.1 and Python 3.12 (offline training/export and reference checks only), nginx, Docker Compose,
Git/GitHub, GitHub Actions.

## Container configuration
Two images are built from separate Dockerfiles: `backend/Dockerfile` (python:3.12-slim,
pinned requirements, app + preprocessing + model bundle) and `frontend/Dockerfile`
(multi-stage: Node build, nginx serve). `compose.yaml` starts both services, publishes ports
5000 and 4200, and starts the frontend only after the backend health check passes.
`.dockerignore` files keep virtual environments, `node_modules`, caches, `.git`, and raw
model pickles out of the build contexts. The 215 MB training CSV is excluded from Git
and Docker.

## Repository and CI
Repository: [GITHUB URL]. The workflow `ci.yml` runs on pushes and pull requests to `main`:
(1) backend pytest suite including real model predictions, (2) Angular production build,
(3) Docker image build, stack start, and a smoke test that posts a sample record through the
nginx proxy. A separate workflow publishes the static UI to GitHub Pages: [PAGES URL].

## Verification evidence
- Local run: [Figure X — screenshot of the UI showing a prediction]
- Compose status: [Figure X — `docker compose ps` showing both containers Up/healthy]
- CI: [Figure X — green workflow run, commit [SHA]]
- Test result: raw-input pipeline reproduces the original test accuracy (0.7600) on all
  116,122 test rows (see `docs/scaler_recovery.md`).

## Issues encountered and resolved
[Add real ones, e.g. container bound to 127.0.0.1 so the port mapping did not work -> made
host configurable via HOST=0.0.0.0.]

## Limitations
A green CI run shows that the tests pass and the images build and answer a request. It is not
evidence of production readiness, public deployment, or continuous deployment. The GitHub
Pages site hosts only the static UI; predictions require the PHP service. Reported accuracy
(76.0%) is a property of the model evaluation, not of the pipeline.
