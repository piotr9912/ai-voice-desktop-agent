import os
import socket
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from voice import files, launch
from voice.app import app


class Launch(unittest.TestCase):
    def test_external_navigation_without_metadata(self):
        client = TestClient(app, base_url="http://127.0.0.1:8011")
        for origin in ("null", "https://example.org"):
            headers = {"Origin": origin, "Sec-Fetch-Site": "cross-site"}
            page = client.get("/", headers=headers)
            self.assertEqual(page.status_code, 200)
            self.assertIn("Echo 1.1", page.text)
            self.assertNotIn("X-Echo-Key", page.text)
            self.assertEqual(client.get("/api/info", headers=headers).status_code, 403)

    def test_auto_open_real_server(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.dict(os.environ, ECHO_FOLDER=folder),
            patch.object(files, "ROOT", Path(folder).resolve()),
            patch.object(app.state, "port", app.state.port),
            patch.object(launch.webbrowser, "open_new_tab") as opened,
            socket.socket() as sock,
        ):
            sock.bind(("127.0.0.1", 0))
            port = app.state.port = sock.getsockname()[1]
            server = launch.DesktopServer(
                launch.uvicorn.Config(app, port=port, log_config=None)
            )
            signal = threading.Event()
            opened.side_effect = lambda url: signal.set()
            worker = threading.Thread(
                target=server.run, kwargs={"sockets": [sock]}, daemon=True
            )
            worker.start()
            try:
                self.assertTrue(signal.wait(10))
                url = f"http://127.0.0.1:{port}/"
                opened.assert_called_once_with(url)
                with httpx.Client(trust_env=False) as client:
                    self.assertIn("Echo 1.1", client.get(url).text)
                    self.assertEqual(client.get(url + "api/info").status_code, 200)
                    self.assertEqual(
                        client.get(url, headers={"Host": "example.org"}).status_code,
                        403,
                    )
            finally:
                server.should_exit = True
                worker.join(10)
