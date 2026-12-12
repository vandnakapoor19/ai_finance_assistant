# Docker and AWS deployment

This setup builds two Linux containers: Nginx serves the compiled React app and
proxies `/api/`, `/docs`, `/redoc`, and `/openapi.json` to FastAPI. Only the web
container publishes a host port. The backend runs as a non-root user with one
worker, preserving the application's existing single-instance SQLite design.

These instructions assume an existing EC2 host. They do not change your AWS
resources or replace an existing deployment automatically. ECS/Fargate needs a
task definition, service networking, and storage configuration instead of Compose.

## Run locally

Install/start Docker Desktop with Linux containers and the Docker Compose plugin.
From the repository root, preserve your existing `.env`; if you do not have one,
copy `.env.example` to `.env` and enter your API keys. Then run:

```sh
docker compose up -d --build
docker compose ps
docker compose logs --tail=100 api
```

Open the app at <http://localhost:8080>, API documentation at
<http://localhost:8080/docs>, and backend health at
<http://localhost:8080/api/health>. In Swagger, execute `POST /api/chat` with:

```json
{"agent":"finance","question":"What is finance?"}
```

The web image contains no API keys. Compose reads selected values from `.env`
and injects them only into the backend at runtime. The build context excludes
private environment files, AWS credentials, local databases, and dependencies.
Do not paste `docker compose config` output into public reports: resolved
configuration can contain secrets. `docker compose config --quiet` validates
without displaying them.

The Docker configuration uses offline TF-IDF/FAISS. Optional semantic embeddings
are not installed in this image. Provider keys are optional for startup; generated
answers and live market requests require working credentials and quota. Docker
does not resolve an OpenAI project spending limit.

## Use on an existing EC2 instance

1. Install Docker Engine and the Compose plugin appropriate to the instance OS.
   Follow [AWS's Docker installation instructions](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-docker.html)
   and [Docker's Compose plugin instructions](https://docs.docker.com/compose/install/linux/).
   Check `docker version` and `docker compose version` before continuing.
2. Copy or check out this repository on the instance, retaining `package-lock.json`.
   Create a private `.env` there using `.env.example`; do not commit credentials.
3. If the instance already has Nginx/another reverse proxy on ports 80/443, keep
   the default `127.0.0.1:8080` binding and have that proxy forward the app host
   to `http://127.0.0.1:8080`. This preserves the existing public listener.
4. For direct access or an Application Load Balancer, set the following in `.env`:

   ```dotenv
   FINNIE_BIND_ADDRESS=0.0.0.0
   FINNIE_HTTP_PORT=8080
   ```

   Permit TCP 8080 in the EC2 security group only from the intended clients or
   the ALB security group. An ALB target group should use HTTP port 8080 and
   health-check path `/api/health`. Terminate HTTPS at the existing proxy or ALB.
   Port 8000 does not need an inbound security-group rule.
5. Run `docker compose up -d --build`, then check health locally:

   ```sh
   curl -f http://127.0.0.1:8080/api/health
   docker compose ps
   docker compose logs --tail=100 api web
   ```

   For direct access, open `http://INSTANCE_PUBLIC_IP:8080` and append `/docs`
   to inspect backend responses. Replace `INSTANCE_PUBLIC_IP` with your address.
   With a proxy or ALB, use its configured HTTPS domain instead.

Use an instance with enough memory to build the frontend and load scikit-learn/
FAISS; a very small instance can run out of memory during builds. For deployments
using prebuilt registry images, build for the instance's CPU architecture.

The app still has no user authentication or user-bound storage. Restrict access
to your intended demonstration audience; the Docker packaging does not add these
application features.

## Persistence, updates, and troubleshooting

`finnie-data` persists the retrieval index, market cache/request budgets, and
opt-in conversation memory across container replacements. It is local to the
Docker host; replacing an EC2 instance requires restoring backed-up data.
This Compose stack is for one API instance, not shared SQLite across replicas.

```sh
# Rebuild after checking out updated source; named-volume data is retained.
docker compose up -d --build
# Rebuild the index after changing the corpus, then restart for fresh in-memory data.
docker compose exec api python -m src.core.knowledge --build
docker compose restart api
# Stop the stack while retaining its data.
docker compose down
```

Do not use `docker compose down --volumes` unless you intend to delete stored
data. New images contain updated corpus files; existing index fingerprints
invalidate old index data automatically. API environment changes require
`docker compose up -d` to recreate the affected service, rather than just restart.

If port 8080 is occupied, set another `FINNIE_HTTP_PORT` and adjust the proxy/ALB
configuration accordingly. A web container health check verifies Nginx; use
`/api/health` to verify the complete proxy-to-backend path.

The web service initially waits for backend health using Compose's
[`service_healthy` dependency](https://docs.docker.com/compose/how-tos/startup-order/).
Nginx re-resolves the backend service address after container replacement.
Unhealthy status alone does not trigger a Docker restart; `unless-stopped`
restarts exited processes. No automatic host or AWS deployment is performed.
