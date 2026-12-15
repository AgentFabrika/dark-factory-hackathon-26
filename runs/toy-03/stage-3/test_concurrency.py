import http.client
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from concurrency import BurstHTTPServer, REQUEST_QUEUE_SIZE


class TinyHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format, *args):
        pass

    def do_GET(self):
        body = b"ok"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class ConcurrencyTests(unittest.TestCase):
    def test_exports_increased_backlog_subclass(self):
        self.assertTrue(issubclass(BurstHTTPServer, ThreadingHTTPServer))
        self.assertEqual(REQUEST_QUEUE_SIZE, 128)
        self.assertEqual(BurstHTTPServer.request_queue_size, 128)
        self.assertTrue(BurstHTTPServer.daemon_threads)
        self.assertTrue(BurstHTTPServer.allow_reuse_address)

    def test_twenty_simultaneous_connections_are_served(self):
        server = BurstHTTPServer(("127.0.0.1", 0), TinyHandler)
        thread = threading.Thread(
            target=server.serve_forever,
            kwargs={"poll_interval": 0.01},
            daemon=True,
        )
        thread.start()
        port = server.server_address[1]
        try:
            clients = 20
            barrier = threading.Barrier(clients)
            results = [None] * clients
            errors = []

            def worker(index):
                try:
                    barrier.wait()
                    connection = http.client.HTTPConnection(
                        "127.0.0.1", port, timeout=5
                    )
                    try:
                        connection.request("GET", "/")
                        response = connection.getresponse()
                        data = response.read()
                        results[index] = (response.status, data)
                    finally:
                        connection.close()
                except Exception as exc:
                    errors.append(repr(exc))

            workers = [
                threading.Thread(target=worker, args=(i,)) for i in range(clients)
            ]
            for item in workers:
                item.start()
            for item in workers:
                item.join()

            self.assertEqual(errors, [])
            self.assertEqual(results, [(200, b"ok")] * clients)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)


if __name__ == "__main__":
    unittest.main()
