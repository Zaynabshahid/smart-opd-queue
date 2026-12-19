"""Start the server:  python -m backend"""

import argparse

import uvicorn

from backend.app import create_app
from backend.config import Settings
from engine import STRATEGIES


def main() -> None:
    parser = argparse.ArgumentParser(description="Smart OPD Queue System backend")
    parser.add_argument("--host", help="address to listen on (default 127.0.0.1)")
    parser.add_argument("--port", type=int, help="port to listen on (default 8000)")
    parser.add_argument("--strategy", choices=STRATEGIES, help="scheduling strategy for the live queue")
    parser.add_argument("--db", help="path of the SQLite file")
    args = parser.parse_args()

    settings = Settings.from_env(
        host=args.host, port=args.port, strategy=args.strategy, db_path=args.db
    )
    print("Smart OPD Queue System")
    print("  strategy   %s" % settings.strategy)
    print("  API docs   http://%s:%d/docs" % (settings.host, settings.port))
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port, log_level="info")


if __name__ == "__main__":
    main()
