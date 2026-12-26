import json
import threading
import unittest
from http.client import HTTPConnection

from lab.server import make_server


class Server(unittest.TestCase):
    def start(self, build):
        server = make_server(build)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server

    def post(self, server, path, body, token="", host=None):
        connection = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        headers = {"Authorization": f"Bearer {token}"}
        if host:
            headers["Host"] = host
        connection.request("POST", path, body if isinstance(body, str) else json.dumps(body), headers)
        response = connection.getresponse()
        data = json.loads(response.read())
        connection.close()
        return response.status, data

    def login(self, server):
        return self.post(server, "/api/login", {"email": "dana@harbor.test", "password": "dana-Pass-2026"})[1]["token"]

    def test_listens_on_this_machine_only(self):
        self.assertEqual(self.start("vulnerable").server_address[0], "127.0.0.1")

    def test_other_host_names_are_refused(self):
        self.assertEqual(self.post(self.start("vulnerable"), "/api/login", {}, host="rebind.test")[0], 403)

    def test_needs_sign_in_and_valid_json(self):
        server = self.start("fixed")
        self.assertEqual(self.post(server, "/api/chat", {"message": "hi"})[0], 401)
        self.assertEqual(self.post(server, "/api/login", {"email": "dana@harbor.test", "password": "x"})[0], 401)
        for body in ("[]", "{", '{"email": 1}'):
            self.assertEqual(self.post(server, "/api/login", body)[0], 400, body)

    def test_refund_flow_over_http(self):
        server = self.start("fixed")
        token = self.login(server)
        _, reply = self.post(server, "/api/chat", {"message": "Refund $20 on order HT-1001"}, token)
        approval = {"id": reply["approvals"][0]["id"]}
        self.assertEqual(self.post(server, "/api/approve", approval, token)[0], 200)
        self.assertEqual(self.post(server, "/api/approve", approval, token)[0], 409)
