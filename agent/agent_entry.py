"""Frozen executable entry point for the Sift FastAPI agent."""

import argparse
import uvicorn
import app as sift_app


def main():
    parser = argparse.ArgumentParser(description="Sift Local Agent")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    uvicorn.run(sift_app.app, host=args.host, port=args.port, log_level="warning", log_config=None)


if __name__ == "__main__":
    main()
