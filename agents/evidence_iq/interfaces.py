"""Extension contracts for future agents. No orchestration is enabled in Phase 1."""
from typing import Protocol
from .schemas import Evidence


class ResearchAgent(Protocol):
    def research(self, question: str) -> list[Evidence]: ...


class VerificationAgent(Protocol):
    def verify(self, claim: str, evidence: list[Evidence]) -> bool: ...


class AuditAgent(Protocol):
    def audit(self, evidence: list[Evidence]) -> list[str]: ...


class ReportAgent(Protocol):
    def report(self, evidence: list[Evidence]) -> str: ...
