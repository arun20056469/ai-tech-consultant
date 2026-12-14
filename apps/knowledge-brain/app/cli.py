"""Command line helpers for local development and demos."""

from __future__ import annotations

import argparse
import json

from .config import get_settings
from .db import init_db
from .ingestion.service import ingest_fixtures, ingest_sitemap
from .retrieval.answerer import answer_question


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Tech Consultant - Knowledge Brain")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("ingest-fixtures", help="Ingest the bundled help-center mirror")
    sitemap = sub.add_parser("ingest-sitemap", help="Crawl and ingest a live sitemap")
    sitemap.add_argument("url")
    query = sub.add_parser("query", help="Ask a question against the local index")
    query.add_argument("question")
    query.add_argument("--top-k", type=int, default=6)
    sub.add_parser("stats", help="Print index statistics")

    args = parser.parse_args()
    init_db()
    settings = get_settings()

    if args.command == "ingest-fixtures":
        print(json.dumps(ingest_fixtures(settings).as_dict(), indent=2))
    elif args.command == "ingest-sitemap":
        print(json.dumps(ingest_sitemap(args.url, settings).as_dict(), indent=2))
    elif args.command == "query":
        print(json.dumps(answer_question(args.question, top_k=args.top_k, settings=settings), indent=2))
    elif args.command == "stats":
        from .db import session

        with session() as conn:
            print(json.dumps({
                "articles": conn.execute("SELECT COUNT(*) AS n FROM articles WHERE active=1").fetchone()["n"],
                "chunks": conn.execute("SELECT COUNT(*) AS n FROM chunks").fetchone()["n"],
                "queries": conn.execute("SELECT COUNT(*) AS n FROM query_log").fetchone()["n"],
            }, indent=2))


if __name__ == "__main__":
    main()
