"""The HTTP API: the FastAPI service that answers questions over the 10-K graph.

This is the outermost layer of the project. It loads the shared resources (the embedding
model and the Neo4j connection) once and exposes the retrieval pipeline over HTTP, so a UI
or an evaluation script can use it without importing Python code.
"""
