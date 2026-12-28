# Tasks

All tasks available in this repo are listed below, all managed by `mise`. Run any task with `mise run <task>`. List them anytime with `mise tasks ls`.

**Never `cd` into a subdirectory to run a task.** Every task is preconfigured (via `#MISE dir=...`) to run correctly from anywhere under the repo, so run `mise run <task>` directly without changing directories first.

**These are the only tasks that exist.** Do not invent task names, flags, or usages beyond what is documented here. Tasks are defined either inline in [`mise.toml`](../../mise.toml) or as `#MISE`-annotated scripts under `scripts/`, `backend/scripts/`, and `frontend/scripts/`. If you need something not covered here, add a new script or `mise.toml` task rather than guessing at one.

**Keep shell logic out of `mise.toml`** (see [`inline-scripts.md`](inline-scripts.md)). Inline `mise.toml` tasks only compose existing tasks via `depends` or `mise run <task>`. Anything more lives as a `#MISE`-annotated script under `scripts/`, `backend/scripts/`, or `frontend/scripts/`, partly because inline tasks run under `sh` rather than bash.

## Setup

| Task           | Description                                                                      | Notes                                                                                 |
| -------------- | -------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| `setup:dotenv` | Setup environment variables for local development                                | Generates `instance/local.env` with random secrets. Skips if the file already exists. |
| `setup:db`     | Setup empty database for local development (data will NOT persist, not for prod) | Runs `start:db` then `db:upgrade`.                                                    |

## Dev servers

| Task             | Description                                                                | Notes                                                          |
| ---------------- | -------------------------------------------------------------------------- | -------------------------------------------------------------- |
| `start`          | Start all dev servers                                                      | Runs `start:backend` and `start:frontend` in parallel.         |
| `start:backend`  | Start backend server with hot reload                                       | `fastapi dev` on `0.0.0.0:8000` with `--reload`.               |
| `start:frontend` | Start frontend server with hot reload                                      | `vite` dev server (`localhost:5173`).                          |
| `start:db`       | Start PostgreSQL container for local development (data will NOT persist)   | Recreates the `kayman-db` container, starts Docker if needed.  |
| `start:db-dev`   | Start PostgreSQL, upgrade schema, and seed mock data for local development | Depends on `setup:db`. Forwards extra args to the seed script. |

## Database

| Task         | Description                                  | Usage / Notes                                                          |
| ------------ | -------------------------------------------- | ---------------------------------------------------------------------- |
| `db:upgrade` | Upgrade database schema                      | Runs `alembic upgrade head`. Refuses when `MISE_ENV` includes `production` or `ENVIRONMENT=production`, unless `-- --force`. |
| `db:backup`  | Backup PostgreSQL database to a local dump file | Writes `kayman_<timestamp>.dump` in `backend/`. Reads `instance/.env`. |
| `db:restore` | Restore PostgreSQL database from a dump file | `mise run db:restore -- path/to/data.dump [--force]`. Reads `instance/.env`. Refuses when `MISE_ENV` includes `production` or `ENVIRONMENT=production`, unless `--force`. |

## Build

| Task                   | Description                           | Usage / Notes                                                        |
| ---------------------- | ------------------------------------- | -------------------------------------------------------------------- |
| `build:frontend`       | Build frontend for production         | `tsc --build` then `vite build`.                                     |
| `build:router`         | Generate frontend TanStack router     | `tsr generate`.                                                      |
| `build:openapi-spec`   | Build OpenAPI specification JSON      | `mise run build:openapi-spec -- <json_path>` (output path required). |
| `build:openapi-client` | Build OpenAPI client for the frontend | Generates the spec to a temp file, then runs `openapi-ts`.           |
| `build:docker`         | Build Docker image                    | Builds `tomy0000000/kayman:latest`.                                  |
| `build:icon`           | Build icon deliverables (favicon, PWA icons, touch icon, avatar) | Outputs to `frontend/public/` and `icon/dist/` per the spec table in `icon/README.md`. Needs `magick` from mise `[tools]` and `pnpm -C icon install` for the `render.mjs` SVG renderer. |
| `build:og-image`       | Build social preview images (og-image, GitHub social) | Outputs `frontend/public/og-image.png` (1200×630) and `icon/dist/github-social.png` (1280×640). Same tool requirements as `build:icon`. |
| `build:icon-bundle`    | Build icon + social preview images | Runs `build:icon` and `build:og-image`. |
| `build:cli`            | Build the kayman CLI binary | Runs `build:openapi-spec` into `cli/openapi.json`, then `go build` with the spec embedded and `git describe` as the version. Outputs `cli/kayman`. Pilot, see `cli/README.md`. |

## Format

| Task              | Description                   | Notes                 |
| ----------------- | ----------------------------- | --------------------- |
| `format:backend`  | Format backend with ruff      | `ruff format kayman`. |
| `format:frontend` | Format frontend with Prettier | `prettier --write .`. |

## Lint

| Task            | Description     | Notes                                                         |
| --------------- | --------------- | ------------------------------------------------------------- |
| `lint:backend`  | Lint backend    | `mypy`, `ruff check`, and `ruff format --check`.              |
| `lint:frontend` | Lint frontend   | `tsc --build --noEmit`, `eslint .`, and `prettier --check .`. |
| `lint:docker`   | Lint Dockerfile | `hadolint Dockerfile`.                                        |

## Test

| Task           | Description  | Notes                                                            |
| -------------- | ------------ | ---------------------------------------------------------------- |
| `test:backend` | Test backend | Runs `pytest`, then prints the path to the HTML coverage report. |

## Preview

| Task               | Description                                                 | Notes                                                      |
| ------------------ | ----------------------------------------------------------- | ---------------------------------------------------------- |
| `preview:frontend` | Preview production build locally                            | Depends on `build:frontend`, then `vite preview`.          |
| `preview:docker`   | Preview docker run by connecting to the development environment | Runs the image with `instance/development.env` on `:8000`. |

## Release

Hidden from `mise tasks ls` (`#MISE hide=true`). The release workflow calls them by path. Don't run them locally.

| Task                   | Description                                        | Usage / Notes                                                                 |
| ---------------------- | -------------------------------------------------- | ----------------------------------------------------------------------------- |
| `release:next-version` | Print the next release version and commit          | `[version]` overrides the minor bump. Prints nothing when there is nothing to release. |
| `release:draft`        | Replace old draft releases with a new draft        | `<version> <sha> <notes-file>`.                                               |
| `release:bump`         | Commit the version bump, move `main`, merge back   | `<version> <sha>`. Bumps on top of `<sha>`, so later `develop` commits wait for the next release. Refuses if `develop` no longer contains `<sha>`. |

## Other

| Task              | Description                                                             | Notes                                                                                                 |
| ----------------- | ----------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| `postinstall`     | Frontend post-install hook (no `#MISE description`)                     | Generates the OpenAPI client and router. On Vercel, also downloads the schema first.                  |
| `download-schema` | Download the OpenAPI schema from a running API (no `#MISE description`) | Requires the `API_HOST` env var. Fetches `https://${API_HOST}/openapi.json` into `/tmp/openapi.json`. |
