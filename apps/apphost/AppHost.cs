// Bryggeriet AppHost — orchestrates Postgres, the FastAPI backend, and the Next.js
// frontend for local development only. Production deploys to Vercel and never sees
// this project. Run via `aspire run --project apps/apphost` (or `dotnet run` from here).

var builder = DistributedApplication.CreateBuilder(args);

const int apiPort = 8000;
const int webPort = 3000;
const int postgresPort = 5432;

// Pin the postgres password to a known value so the FastAPI app can use a
// predictable asyncpg URL. The container only listens on localhost; these
// credentials are dev-only and intentionally trivial.
var postgresPassword = builder.AddParameter("postgres-password", "bryggeriet", secret: true);

var postgres = builder
    .AddPostgres("postgres", password: postgresPassword)
    .WithImageTag("16")
    .WithHostPort(postgresPort)
    .WithDataVolume();

var db = postgres.AddDatabase("bryggeriet");

// Build the asyncpg URL as a plain string before passing it to WithEnvironment.
// Aspire 13's WithEnvironment overload set includes a ReferenceExpression variant
// whose interpolated-string handler constrains arguments to IValueProvider, so
// an inline $"...{postgresPort}..." picks the wrong overload and fails to compile
// on the int interpolation. String concatenation produces a plain `string` and
// resolves to the unambiguous `WithEnvironment(string, string)` overload.
string databaseUrl =
    "postgresql+asyncpg://postgres:bryggeriet@localhost:"
    + postgresPort
    + "/bryggeriet";

// One-shot Alembic migration runner. Starts after Postgres is healthy, runs
// `uv run alembic upgrade head` to apply any pending migrations, and exits
// with code 0 on success. The api then WaitsForCompletion on this resource
// so it never starts against an unmigrated schema. `alembic upgrade head` is
// a no-op when the database is already current, so this is cheap on
// subsequent `aspire run` invocations.
var migrate = builder
    .AddExecutable("migrate", "uv", "../api", "run", "alembic", "upgrade", "head")
    .WaitFor(db)
    .WithEnvironment("BRYGGERIET_DATABASE_URL", databaseUrl);

// One-shot dev fixture loader. Inserts two users, two recipes, and a brew
// with three events so a fresh `docker volume rm` + `aspire run` lands you
// in a usable UI instead of empty list pages. Idempotent (the script
// checks for a marker user before doing anything), so subsequent runs are
// effectively free.
var seed = builder
    .AddExecutable("seed", "uv", "../api", "run", "python", "-m", "bryggeriet_api.seed")
    .WaitForCompletion(migrate)
    .WithEnvironment("BRYGGERIET_DATABASE_URL", databaseUrl);

var api = builder
    .AddUvicornApp("api", "../api", "bryggeriet_api.main:app")
    .WithUv()
    .WithoutHttpsCertificate()
    .WithHttpEndpoint(port: apiPort)
    .WithHttpHealthCheck("/healthz")
    .WaitForCompletion(seed)
    .WithEnvironment("BRYGGERIET_DATABASE_URL", databaseUrl);

builder
    .AddNextJsApp("web", "../web")
    .WithBrowserLogs()
    .WithReference(api)
    .WithHttpEndpoint(port: webPort)
    .WithEnvironment("API_INTERNAL_URL", api.GetEndpoint("http"));

builder.Build().Run();
