import argparse
import functools
import http.server
import os
import socketserver
import webbrowser

from src.dashboard_builder import build_dashboard


def main():
    parser = argparse.ArgumentParser(description="Build and serve the ABC Motors Interactive BI Dashboard")
    parser.add_argument("--mode", choices=["local", "aws"], default="local", help="Load Gold data from local data/gold/ or live AWS S3")
    parser.add_argument("--bucket", default=None, help="S3 bucket name (for --mode aws)")
    parser.add_argument("--region", default=None, help="AWS region")
    parser.add_argument("--port", type=int, default=8050, help="Local port (default: 8050)")
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open browser tab")
    args = parser.parse_args()

    output_path, _ = build_dashboard(mode=args.mode, bucket_name=args.bucket, region_name=args.region)
    serve_dir = os.path.dirname(output_path)

    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=serve_dir)
    socketserver.TCPServer.allow_reuse_address = True

    url = f"http://localhost:{args.port}/index.html"
    with socketserver.TCPServer(("127.0.0.1", args.port), handler) as httpd:
        print(f"\n[LIVE] Dashboard running at {url}")
        print("       Press Ctrl+C to stop the server.\n")
        if not args.no_browser:
            webbrowser.open(url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n[STOP] Dashboard server stopped.")


if __name__ == "__main__":
    main()
