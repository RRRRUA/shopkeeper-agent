import asyncio
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app.clients.embedding_client_manager import EmbeddingClientManager
from app.conf.app_config import EmbeddingConfig


class EmbeddingClientManagerTest(unittest.TestCase):
    def test_sync_and_async_embeddings_use_configured_local_endpoint(self):
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                requests.append((self.path, payload["inputs"]))
                body = json.dumps([[0.25, 0.5] for _ in payload["inputs"]]).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            manager = EmbeddingClientManager(
                EmbeddingConfig(
                    host="127.0.0.1",
                    port=server.server_port,
                    model="BAAI/bge-large-zh-v1.5",
                )
            )
            manager.init()
            client = manager.client
            self.assertEqual(client.embed_documents(["first\nline", "second"]),
                             [[0.25, 0.5], [0.25, 0.5]])
            self.assertEqual(client.embed_query("query"), [0.25, 0.5])

            async def check_async():
                self.assertEqual(await client.aembed_documents(["async\ntext"]),
                                 [[0.25, 0.5]])
                self.assertEqual(await client.aembed_query("async query"), [0.25, 0.5])

            asyncio.run(check_async())
            self.assertEqual(requests, [
                ("/", ["first line", "second"]),
                ("/", ["query"]),
                ("/", ["async text"]),
                ("/", ["async query"]),
            ])
        finally:
            server.shutdown()
            thread.join()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
