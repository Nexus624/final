"""Repository layer: the only place that issues database queries for the market data hub.

Services call these functions with plain Python values and receive ORM rows or DataFrames,
so the storage backend (SQLite today, Supabase Postgres later) can change without touching
business logic.
"""
