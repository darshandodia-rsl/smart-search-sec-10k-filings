"""One-command start and stop for a live demo of the question-answering service.

`start` brings up everything a demo needs (Docker, Neo4j, the API + web UI) and waits until
it is ready; `stop` shuts it down again. Neither runs ingestion, extraction or any LLM call,
so starting and stopping a demo costs no quota.
"""
