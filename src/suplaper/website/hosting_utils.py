import signal
from threading import Thread
from wsgiref.simple_server import WSGIServer, make_server

from suplaper.website import Website


def shutdown(server: WSGIServer) -> None:
    # WSGI catches KeyboardInterrupt inside a request; shutdown must run outside it.
    for number in (signal.SIGTERM, signal.SIGINT):
        _ = signal.signal(
            number, lambda number, frame: Thread(target=server.shutdown).start()
        )


def serve(website: Website, host: str, port: int, *, factory: type[WSGIServer] = WSGIServer) -> None:
    with make_server(
        host, port, website, server_class=factory
    ) as server:
        shutdown(server)
        print(
            f"http://{host}:{server.server_port}", flush=True
        )
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
