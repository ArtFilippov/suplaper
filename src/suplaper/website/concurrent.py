from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIServer


# Concurrent GUI requests allow publication while a browser awaits its manual cycle.
class Concurrent(ThreadingMixIn, WSGIServer):
    pass
