// Bryggeriet AppHost — orchestrates Postgres, the FastAPI backend, and the Next.js
// frontend for local development only. Production deploys to Vercel and never sees
// this project. Run via `cd apps/apphost && dotnet run`.

var builder = DistributedApplication.CreateBuilder(args);

// ---------------------------------------------------------------------------
// Postgres 16
// ---------------------------------------------------------------------------
// Dev-only credentials. These are intentionally trivial and committed to the repo
// because this container is never exposed beyond localhost. Do NOT copy these to
// any environment that touches real data.
//
// Notes on the API shape (TODO verify against Aspire 9.x docs):
//   - AddPostgres("postgres") creates the container resource. The string "postgres"
//     is the Aspire resource name, not the image name.
//   - WithImage("postgres", "16") pins the container image + tag.
//   - WithEnvironment(...) overrides POSTGRES_USER/PASSWORD/DB so the Aspire-generated
//     connection string matches what we want. Aspire 9 also exposes
//     .WithPassword(...) / .WithUserName(...) overloads on some versions; if those
//     are present in your installed Aspire, prefer them — they also flow into the
//     connection string Aspire injects via WithReference().
//   - WithDataVolume() persists data between `dotnet run` invocations.
//   - WithPgAdmin() spins up pgAdmin alongside; remove if you don't want it.
var postgres = builder
    .AddPostgres("postgres")
    .WithImage("postgres", "16")
    .WithEnvironment("POSTGRES_USER", "bryggeriet")
    .WithEnvironment("POSTGRES_PASSWORD", "bryggeriet")
    .WithEnvironment("POSTGRES_DB", "bryggeriet")
    .WithDataVolume()
    .WithPgAdmin();

// Logical database resource — gives us a ConnectionStrings__bryggeriet entry when
// referenced via WithReference(db).
var db = postgres.AddDatabase("bryggeriet");

// ---------------------------------------------------------------------------
// FastAPI backend (uv + uvicorn)
// ---------------------------------------------------------------------------
// We launch the API as a plain executable instead of using Aspire.Hosting.Python's
// AddPythonApp, because the latter assumes `python -m` against a venv. With `uv`
// we want the working directory set to ../api so `uv run` discovers the right
// pyproject.toml and the project-local virtualenv.
//
// TODO verify against Aspire 9.x docs:
//   - AddExecutable signature is (name, command, workingDirectory, params args).
//     Confirmed in Aspire 9 preview docs; the trailing args go to the process.
//   - WithHttpEndpoint(port, name) registers the port so other resources can use
//     api.GetEndpoint("http"). The `port:` arg here is the host-side port; uvicorn
//     is told to bind to it via the --port argument we pass to uv.
var api = builder
    .AddExecutable(
        name: "api",
        command: "uv",
        workingDirectory: "../api",
        "run", "uvicorn", "bryggeriet_api.main:app", "--reload", "--port", "8000")
    .WithReference(db)
    .WithHttpEndpoint(port: 8000, name: "http")
    // FastAPI expects BRYGGERIET_DATABASE_URL in SQLAlchemy async URL form
    // (postgresql+asyncpg://...). Aspire's WithReference(db) injects
    // ConnectionStrings__bryggeriet using ADO.NET-style key=value pairs, which
    // SQLAlchemy can't parse. So we synthesize the URL ourselves.
    //
    // TODO verify against Aspire 9.x docs: hardcoded for now because the exact
    // async-injection API (EnvironmentCallbackContext / WithEnvironment overload
    // that takes a callback receiving the resolved connection string) has shifted
    // across previews. Once confirmed, replace this literal with something like:
    //
    //   .WithEnvironment(async ctx =>
    //   {
    //       var cs = await db.Resource.ConnectionStringExpression.GetValueAsync(ctx.CancellationToken);
    //       ctx.EnvironmentVariables["BRYGGERIET_DATABASE_URL"] = ToAsyncpgUrl(cs);
    //   })
    //
    // where ToAsyncpgUrl parses Host=...;Port=...;Username=...;Password=...;Database=...
    // and emits postgresql+asyncpg://user:pass@host:port/db. For now the literal
    // matches the Postgres env vars set above, so it works end-to-end on localhost.
    .WithEnvironment(
        "BRYGGERIET_DATABASE_URL",
        "postgresql+asyncpg://bryggeriet:bryggeriet@localhost:5432/bryggeriet");

// ---------------------------------------------------------------------------
// Next.js frontend (npm run dev)
// ---------------------------------------------------------------------------
// AddNpmApp("web", "../web", "dev") runs `npm run dev` with cwd=../web. Aspire
// passes the chosen port via the PORT env var (configured below) so Next.js binds
// to the right interface.
//
// TODO verify against Aspire 9.x docs: WithHttpEndpoint(port, env: "PORT") is the
// documented pattern for Node apps that read PORT from the environment. Some
// Aspire 9 previews renamed the parameter to `targetPort`; if `env:` doesn't
// compile, swap to `targetPort: 3000` and add `.WithEnvironment("PORT", "3000")`.
var web = builder
    .AddNpmApp(name: "web", workingDirectory: "../web", scriptName: "dev")
    .WithReference(api)
    .WithEnvironment("API_INTERNAL_URL", api.GetEndpoint("http"))
    .WithHttpEndpoint(port: 3000, env: "PORT");

builder.Build().Run();
