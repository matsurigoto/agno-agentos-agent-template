# Detecting test commands

| File present | Setup | Lint | Test |
|---|---|---|---|
| `pyproject.toml` with `[tool.uv]` / `uv.lock` | `uv sync` | `uv run ruff check .` | `uv run pytest -q` |
| `pyproject.toml` / `requirements*.txt` | `pip install -e .[dev]` or `pip install -r requirements.txt` | `ruff check .` | `pytest -q` |
| `package.json` | `npm ci` | `npm run lint` | `npm test` |
| `*.sln` / `*.csproj` | `dotnet restore` | — | `dotnet test` |
| `pom.xml` | — | — | `mvn -q test` |
| `build.gradle*` | — | — | `gradle test` |
| `go.mod` | — | `go vet ./...` | `go test ./...` |

Only commands in the agent's allowlist can run (python, pytest, pip, git, uv, ruff, npm, npx, node, dotnet, mvn,
gradle, go, make, tox, ...). If a needed tool is missing in the container, report it as an environment issue.
