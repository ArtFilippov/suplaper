import signal
from wsgiref.simple_server import make_server

from suplaper.website import Website


def serve(website: Website, host: str, port: int) -> None:
    _ = signal.signal(
        signal.SIGTERM, signal.default_int_handler
    )
    with make_server(
        host, port, website
    ) as server:
        print(
            f"http://{host}:{server.server_port}", flush=True
        )
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
