#!/usr/bin/env python3
"""
Start the MediVoice web application on http://127.0.0.1:5000

    python run.py                 # normal start
    python run.py --port 8080     # another port
    python run.py --host 0.0.0.0  # allow other devices on the LAN (use HTTPS in production)
"""
import argparse

from medivoice import create_app


def main():
    parser = argparse.ArgumentParser(description="Run the MediVoice server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--debug", action="store_true", help="auto-reload on code changes")
    args = parser.parse_args()

    app = create_app()
    print(f"MediVoice running at http://{args.host}:{args.port}  (Ctrl+C to stop)")
    # threaded=True lets status polling continue while a report is being generated
    app.run(host=args.host, port=args.port, debug=args.debug, threaded=True, use_reloader=args.debug)


if __name__ == "__main__":
    main()
