"""Offline retrieval smoke test for the six demo questions."""
from pathlib import Path

from agents.evidence_iq.ingestion.parser import ingest
from agents.evidence_iq.retrieval.index import Index

folder = Path("agents/evidence_iq/demo_data")
docs = [ingest(p.name, p.read_bytes()) for p in sorted(folder.iterdir())
        if p.suffix in {".pdf", ".csv", ".xlsx", ".txt"}]
index = Index(docs)
questions = [
    "What is the reported annual revenue?",
    "Which documents contain revenue information?",
    "Compare the revenue figures across sources.",
    "What is the total quarterly revenue?",
    "What information is missing?",
    "Show the exact sources supporting your answer.",
]
for question in questions:
    print(f"\n{question}")
    hits = index.search(question)
    if not hits:
        print("  No lexical evidence. Further investigation is needed.")
    for e in hits:
        print(f"  {e.document_name} page={e.page} sheet={e.sheet} row={e.row} line={e.line}: {e.text[:100]}")
