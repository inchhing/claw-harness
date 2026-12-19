"""Persistence models for threads, runs and stored events."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Thread:
    id: str
    title: str | None
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class RunRecord:
    id: str
    thread_id: str
    status: str
    protocol_version: str | None
    input_json: str
    error_code: str | None
    error_message: str | None
    usage_json: str | None
    created_at: str
    started_at: str | None
    finished_at: str | None


@dataclass(frozen=True)
class EventRecord:
    id: int
    thread_id: str
    run_id: str
    seq: int
    type: str
    event_json: str
    created_at: str
