"""LLM backends behind one interface (Groq, plus the Claude and Antigravity workarounds).

Every LLM call in the project goes through here, so rate limits, token budgets and the
response cache apply everywhere and the backend can be swapped in one setting.
"""
