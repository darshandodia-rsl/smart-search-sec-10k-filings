"""Ingestion: turn the downloaded filings into clean, chunked, embedded text.

Loads filings via manifest.csv, recovers section headings, splits sections into chunks
and embeds them. Every later step (extraction, graph, retrieval) works on these chunks.
"""
