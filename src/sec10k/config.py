"""Shared paths and settings for the whole project.

What it does: defines where the data lives (corpus, caches, state files), which embedding
model is used, which 10-K sections we handle, and how to connect to Neo4j. It also loads
the secrets in `.env`.

Why it is needed: every other module (loader, chunker, embedder, graph writers, LLM
backends) imports locations and settings from here instead of working them out itself.
That keeps all settings in one place, so changing one (say, the embedding model) changes
it everywhere at once.
"""

import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

# Project root folder. This file is src/sec10k/config.py, so the root is two levels up.
ROOT = Path(__file__).resolve().parents[2]
# Read secrets and overrides (like the Neo4j password) from .env into environment variables.
load_dotenv(ROOT / ".env")

DATA = ROOT / "data"                                 # all generated data; not in git
CORPUS = DATA / "edgar-software-corpus"              # the downloaded 10-K corpus (read-only)
RAW_10K = CORPUS / "data" / "raw" / "10-K"           # the original filing HTML files
STATE_DIR = DATA / "state"                           # pipeline state: LLM token-budget counters, job store
JOBS_DB = STATE_DIR / "extraction_jobs.sqlite"       # extraction job store: status of every work item
SONNET_ALLOWANCE = STATE_DIR / "sonnet_allowance.json"  # the user's current daytime Sonnet allowance
LOGS_DIR = DATA / "logs"                             # logs of long-running jobs
EXTRACTION_LOG = LOGS_DIR / "extraction.log"         # the extraction runner's full log
# RAGAS evaluation (Phase 7c): the hand-reviewed reference answers (in git) and where one
# evaluation run's collected answers and scores are written.
EVAL_REFERENCES = ROOT / "eval" / "references.json"
EVAL_DIR = DATA / "eval_run1"
EXTRACTION_EVENTS = LOGS_DIR / "extraction_events.jsonl"  # notable run events, one JSON object per line
API_REQUEST_LOG = LOGS_DIR / "api_requests.jsonl"   # one JSON object per /query request (API, Phase 7)
UI_DIST = ROOT / "ui" / "dist"                       # built web UI (`cd ui && npm run build`), served by the API
PROFILE_DIR = DATA / "profile"                       # output of the corpus profiling scripts
HEADINGS_DIR = DATA / "headings"                     # cached bold/italic blocks per filing
ENTITIES_DIR = DATA / "entities"                     # raw GLiNER entities per filing (tier 3, never edited)
ENTITIES_CLEAN_DIR = DATA / "entities_clean"         # cleaned entities per filing, rebuilt from raw
LLM_CACHE_DIR = DATA / "llm_cache"                   # every LLM answer, keyed by prompt + model (never pay twice)
EXTRACT_PROTO_DIR = DATA / "extract_proto"           # LLM extraction prototype results (Phase 3)
RESOLUTION_DIR = DATA / "resolution"                 # entity resolution output: candidate pairs, entity map
ENTITY_MAP = RESOLUTION_DIR / "entity_map.csv"       # spelling key -> entity; read by the graph writer
ENTITY_LINKS = RESOLUTION_DIR / "entity_links.csv"   # PRODUCT_OF / SUBSIDIARY_OF links between entities
CLUSTERS = RESOLUTION_DIR / "clusters.csv"           # risk/theme node -> its cluster; read by the graph writer
# Hand-checked names each corpus company goes by (in git, next to the code that uses it).
COMPANY_ALIASES = ROOT / "src" / "sec10k" / "extract" / "company_aliases.csv"
# Hand decisions on entity pairs (in git); they always beat rules and the LLM.
ENTITY_OVERRIDES = ROOT / "src" / "sec10k" / "resolve" / "overrides.csv"
# Hand-checked spellings of places -> one canonical place (in git); read by the graph writer.
GEOGRAPHY_ALIASES = ROOT / "src" / "sec10k" / "resolve" / "geography_aliases.csv"

# The local embedding model and the size of the vectors it produces. The chunker measures
# chunk sizes with this model's tokenizer, so chunker and embedder must use the same model.
EMBED_MODEL = "BAAI/bge-base-en-v1.5"
EMBED_DIM = 768
# The most tokens bge can read at once. The chunker keeps every chunk below this, and the
# embedder truncates anything longer.
BGE_MAX_TOKENS = 512

# The four 10-K sections we use, in the order they appear in a filing:
# Business, Risk Factors, MD&A, Market Risk.
SECTIONS = ["item_1", "item_1A", "item_7", "item_7A"]


def load_manifest() -> pd.DataFrame:
    """Return the official list of filings to process (950 rows, fiscal years 2015-2024).

    Every pipeline step picks its filings from this list, so they all work on the same set.
    """
    return pd.read_csv(CORPUS / "manifest.csv", dtype={"cik": str})


# Neo4j connection settings (the database runs in Docker, see docker-compose.yml).
# The password is only ever read from .env, never written in code.
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "")

# Where the API server listens (see api/app.py). 127.0.0.1 keeps it on this machine only;
# the API has no login, so only change the host if you mean to expose it.
API_HOST = os.getenv("API_HOST", "127.0.0.1")
API_PORT = int(os.getenv("API_PORT", "8000"))


def load_companies() -> pd.DataFrame:
    """Return the 130 companies in the corpus (rank, cik, ticker, name, sic, ...).

    Used to create the Company nodes in the graph, and later to recognise company names
    mentioned inside filings.
    """
    return pd.read_csv(CORPUS / "companies.csv", dtype={"cik": str})
