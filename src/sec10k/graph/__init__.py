"""The Neo4j graph: connection, extraction schema, and the writers that build the graph.

Ingestion writes the structural graph and chunk vectors here, the extraction pipeline's
facts are loaded here after entity resolution, and retrieval reads from it.
"""
