from http.server import ThreadingHTTPServer

REQUEST_QUEUE_SIZE = 128


class BurstHTTPServer(ThreadingHTTPServer):
    request_queue_size = REQUEST_QUEUE_SIZE
