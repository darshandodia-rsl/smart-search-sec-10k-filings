"""Stop the demo: the API + web UI server, then the Neo4j container.

What it does:
  1. finds every running `sec10k.api.app` server process and asks it to shut down (SIGTERM),
     forcing it (SIGKILL) only if it is still running after 10 seconds
  2. stops the Neo4j container (`docker compose stop`)
Docker (OrbStack) itself is left running, since other things may use it.

Why it is needed: the server holds the embedding model in memory and Neo4j holds its heap
and page cache, about 3 GB together on a 16 GB laptop. After a demo both should be shut down
cleanly. `docker compose stop` keeps the container and the graph in `data/neo4j/`, so the
next `sec10k.demo.start` brings everything back as it was.

Run from the project root:  .venv/bin/python -m sec10k.demo.stop
"""

import os
import signal
import subprocess
import time

from sec10k.config import ROOT

SERVER_PATTERN = r"sec10k\.api\.app"   # regex for the API server's command line (`-m sec10k.api.app`)


def server_pids() -> list[int]:
    """Return the process ids of running API servers, found by their command line.

    Searching by command line also finds a server started by hand or by `/start-up web`,
    not only one started by `sec10k.demo.start`.
    """
    result = subprocess.run(["pgrep", "-f", SERVER_PATTERN], capture_output=True, text=True)
    return [int(p) for p in result.stdout.split() if int(p) != os.getpid()]


def stop_api() -> None:
    """Shut down the API servers: SIGTERM first, so uvicorn closes cleanly, SIGKILL after 10 s."""
    pids = server_pids()
    if not pids:
        print("✓ API server was not running")
        return
    for pid in pids:
        os.kill(pid, signal.SIGTERM)
    deadline = time.time() + 10
    while server_pids() and time.time() < deadline:
        time.sleep(0.5)
    for pid in server_pids():
        os.kill(pid, signal.SIGKILL)
    print(f"✓ API server stopped (pid {', '.join(map(str, pids))})")


def stop_neo4j() -> None:
    """Stop the Neo4j container without removing it, so the stored graph is kept."""
    if subprocess.run(["docker", "info"], capture_output=True).returncode != 0:
        print("✓ Docker is not running, so Neo4j is already stopped")
        return
    result = subprocess.run(["docker", "compose", "stop"], cwd=ROOT, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"✗ docker compose stop failed:\n{result.stderr.strip()}")
        return
    print("✓ Neo4j stopped (graph kept in data/neo4j/)")


def main() -> None:
    """Stop the API first (it uses Neo4j), then Neo4j."""
    stop_api()
    stop_neo4j()
    print("\nDemo stopped. Start again with: .venv/bin/python -m sec10k.demo.start")


if __name__ == "__main__":
    main()
