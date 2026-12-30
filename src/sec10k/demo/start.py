"""Start the demo: Docker, Neo4j and the API + web UI, then wait until questions can be asked.

What it does, in order:
  1. makes sure Docker (OrbStack) is running, opening OrbStack if needed
  2. checks that `.env` sets NEO4J_PASSWORD (the Neo4j container refuses to start without it)
  3. starts the Neo4j container (`docker compose up -d`) and waits until it answers a query
  4. starts the FastAPI server (`sec10k.api.app`) in the background, logging to
     `data/logs/api_server.log`, and waits until `/health` reports "ok"
Each step is skipped if it is already done, so running it twice is harmless.

Why it is needed: a demo needs the graph database and the server that answers questions
(it also serves the web page). Starting them by hand takes several commands and some waiting;
this does it in one go. It makes no LLM call: the server answers with the backend set by
LLM_BACKEND in `.env` (Groq by default) only when someone asks a question.

Run from the project root:   .venv/bin/python -m sec10k.demo.start
Stop everything again with:  .venv/bin/python -m sec10k.demo.stop
"""

import subprocess
import sys
import time
import urllib.error
import urllib.request

from neo4j import GraphDatabase

from sec10k.config import (API_HOST, API_PORT, LOGS_DIR, NEO4J_PASSWORD, NEO4J_URI, NEO4J_USER,
                           ROOT, UI_DIST)

SERVER_LOG = LOGS_DIR / "api_server.log"
HEALTH_URL = f"http://{API_HOST}:{API_PORT}/health"
UI_URL = f"http://{API_HOST}:{API_PORT}/"


def fail(message: str) -> None:
    """Print why the demo could not start and exit with an error code."""
    print(f"✗ {message}")
    sys.exit(1)


def wait_for(check, timeout_s: int, every_s: int) -> bool:
    """Call `check()` every `every_s` seconds until it returns True or `timeout_s` runs out.

    Used for each "start it, then wait until it is really ready" step: a started service
    takes a while before it answers.
    """
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        if check():
            return True
        time.sleep(every_s)
    return check()


def docker_running() -> bool:
    """Return True if the Docker engine answers (`docker info` succeeds)."""
    return subprocess.run(["docker", "info"], capture_output=True).returncode == 0


def start_docker() -> None:
    """Make sure Docker is up; open OrbStack and wait up to 60 seconds if it is not.

    Neo4j runs in a Docker container, so nothing else can start without it.
    """
    if docker_running():
        print("✓ Docker is running")
        return
    print("… starting OrbStack (Docker)")
    subprocess.run(["open", "-a", "OrbStack"], check=False)
    if not wait_for(docker_running, timeout_s=60, every_s=3):
        fail("Docker did not start within 60 s. Open OrbStack by hand and try again.")
    print("✓ Docker is running")


def neo4j_answers() -> bool:
    """Return True if Neo4j accepts a login and answers a tiny query.

    A running container is not enough: the database inside needs some seconds more before
    it accepts connections, and the API needs it from its first request.
    """
    try:
        with GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD)) as driver:
            driver.verify_connectivity()
        return True
    except Exception:  # noqa: BLE001 - any failure just means "not ready yet"
        return False


def start_neo4j() -> None:
    """Start the Neo4j container and wait up to 90 seconds until it answers, then show its size.

    The node count shows that the stored graph (kept in `data/neo4j/`) came back intact.
    """
    if not NEO4J_PASSWORD:
        fail("NEO4J_PASSWORD is not set in .env (copy .env.example and fill it in).")
    if not neo4j_answers():
        print("… starting Neo4j (docker compose up -d)")
        result = subprocess.run(["docker", "compose", "up", "-d"], cwd=ROOT,
                                capture_output=True, text=True)
        if result.returncode != 0:
            fail(f"docker compose up failed:\n{result.stderr.strip()}")
        print("… waiting for Neo4j to accept connections")
        if not wait_for(neo4j_answers, timeout_s=90, every_s=5):
            fail("Neo4j did not answer within 90 s. See: docker compose logs --tail 30 neo4j")
    with GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD)) as driver:
        records, _, _ = driver.execute_query("MATCH (n) RETURN count(n) AS nodes")
    print(f"✓ Neo4j is up ({records[0]['nodes']:,} nodes)")


def health_status() -> int | None:
    """Return the HTTP status of the API's `/health` (200 = ready), or None if nothing answers."""
    try:
        with urllib.request.urlopen(HEALTH_URL, timeout=3) as resp:
            return resp.status
    except urllib.error.HTTPError as exc:   # 503 = server up, but graph or model not ready
        return exc.code
    except (urllib.error.URLError, OSError):
        return None


def start_api() -> None:
    """Start the API server in the background and wait up to 90 seconds for `/health` = ok.

    The server runs in its own session, so it keeps running after this script exits and
    after the terminal is closed. Its output goes to `data/logs/api_server.log`. Startup
    takes a while because the server loads the embedding model before it answers.
    """
    if health_status() == 200:
        print(f"✓ API is already running ({UI_URL})")
        return
    if health_status() is not None:
        fail(f"Something already answers on port {API_PORT} but is not healthy. "
             "Run `python -m sec10k.demo.stop` first.")
    if not (UI_DIST / "index.html").exists():
        print("! The web UI is not built (cd ui && npm install && npm run build); only the API will run.")
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    print(f"… starting the API server (log: {SERVER_LOG.relative_to(ROOT)})")
    with open(SERVER_LOG, "a") as log:
        server = subprocess.Popen([sys.executable, "-m", "sec10k.api.app"], cwd=ROOT,
                                  stdout=log, stderr=subprocess.STDOUT,
                                  stdin=subprocess.DEVNULL, start_new_session=True)
    ready = wait_for(lambda: health_status() == 200 or server.poll() is not None,
                     timeout_s=90, every_s=3)
    if not ready or health_status() != 200:
        fail(f"The API did not become healthy. Last log lines: tail -n 20 {SERVER_LOG}")
    print(f"✓ API is running (pid {server.pid})")


def main() -> None:
    """Run the start-up steps in order and print where to open the demo."""
    start_docker()
    start_neo4j()
    start_api()
    print(f"\nDemo ready: open {UI_URL}")
    print("Stop it with: .venv/bin/python -m sec10k.demo.stop")


if __name__ == "__main__":
    main()
