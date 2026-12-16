import argparse

from .server import serve

parser = argparse.ArgumentParser(description="WIL Observatory")
parser.add_argument("--port", type=int, default=8765)
with serve(parser.parse_args().port) as server:
    print(f"http://127.0.0.1:{server.server_port}/scenarios", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
