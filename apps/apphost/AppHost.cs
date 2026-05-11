// Bryggeriet AppHost — orchestrates Postgres, the FastAPI backend, and the Next.js
// frontend for local development only. Production deploys to Vercel and never sees
// this project. Run via `cd apps/apphost && dotnet run`.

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

var api = builder
    .AddUvicornApp("api", "../api", "bryggeriet_api.main:app")
    .WithUv()
    .WithoutHttpsCertificate()
    .WithHttpEndpoint(port: apiPort)
    .WithHttpHealthCheck("/healthz")
    .WaitFor(db)
    .WithEnvironment(
        "BRYGGERIET_DATABASE_URL",
        $"postgresql+asyncpg://postgres:bryggeriet@localhost:{postgresPort}/bryggeriet"
    );

builder
    .AddNextJsApp("web", "../web")
    .WithBrowserLogs()
    .WithReference(api)
    .WithHttpEndpoint(port: webPort)
    .WithEnvironment("API_INTERNAL_URL", api.GetEndpoint("http"));

builder.Build().Run();
