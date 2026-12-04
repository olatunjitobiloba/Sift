"""Frozen executable entry point for the Sift FastAPI agent."""

import argparse
import os
import uvicorn
import app as sift_app
import voice


def main():
    parser = argparse.ArgumentParser(description="Sift Local Agent")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if os.environ.get("SIFT_NO_VOICE_PREWARM") != "1":
        voice.prewarm_whisper()
    uvicorn.run(sift_app.app, host=args.host, port=args.port, log_level="warning", log_config=None)


if __name__ == "__main__":
    main()
