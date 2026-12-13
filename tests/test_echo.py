import asyncio
import os
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from voice import agent, files, speech
from voice.app import app


class Echo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        env = patch.dict(os.environ, {})
        env.start()
        cls.addClassCleanup(env.stop)
        os.environ.pop("ECHO_FOLDER", None)
        os.environ.pop("ECHO_TEXT_ONLY", None)
        root = patch.object(files, "ROOT", Path(tmp.name).resolve() / "demo")
        root.start()
        cls.addClassCleanup(root.stop)
        cls.client = TestClient(app, base_url="http://127.0.0.1:8011").__enter__()
        cls.addClassCleanup(cls.client.__exit__, None, None, None)
        os.environ["ECHO_FOLDER"] = str(files.ROOT)
        cls.headers = {"X-Echo-Key": cls.client.get("/api/info").json()["key"]}

    def post(self, route, **data):
        return self.client.post("/api/" + route, json=data, headers=self.headers)

    def test_demo_inventory(self):
        names = {p.name for p in files.files()}
        self.assertEqual(names, {"transakcje.csv", "procedura.pdf", "raport.xlsx"})

    def test_examples(self):
        for k, (cmd, _) in agent.COMMANDS.items():
            self.assertEqual(agent.intent(cmd + "."), k)

    def test_negative(self):
        for text in [
            "Nie otwieraj Visual Studio Code",
            "usuń raport",
            "Otwórz VS Code i uruchom program",
            "Otwórz VS Code; echo X",
        ]:
            with self.assertRaises(ValueError):
                agent.intent(text)

    def test_wrong_path(self):
        for name in ["../raport.xlsx", "C:\\raport.xlsx", "transakcje.csv"]:
            self.assertEqual(
                self.post("plan", text="Analizuj Excel", name=name).status_code, 400
            )

    def test_external_link_opens_only_the_homepage(self):
        headers = {
            "Sec-Fetch-Site": "cross-site",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Dest": "document",
        }
        page = self.client.get("/", headers=headers)
        self.assertEqual(page.status_code, 200)
        self.assertIn("text/html", page.headers["content-type"])
        for url in ("/api/info", "/static/main.js"):
            self.assertEqual(self.client.get(url, headers=headers).status_code, 403)
        for extra in ({"Host": "example.org"}, {"Sec-Fetch-Dest": "iframe"}):
            self.assertEqual(
                self.client.get("/", headers=headers | extra).status_code, 403
            )
        response = self.client.post(
            "/api/plan", headers=headers | self.headers, json={"text": "Podsumuj PDF"}
        )
        self.assertEqual(response.status_code, 403)

    def test_origin(self):
        self.assertEqual(
            self.client.get(
                "/api/info", headers={"Origin": "http://example.org"}
            ).status_code,
            403,
        )
        self.assertEqual(self.client.post("/api/confirm", json={}).status_code, 403)

    def test_cancel(self):
        p = self.post("plan", text="Podsumuj PDF").json()
        self.assertEqual(
            self.post("confirm", token=p["token"], approve=False).status_code, 200
        )
        self.assertEqual(
            self.post("confirm", token=p["token"], approve=True).status_code, 400
        )

    def test_expiry(self):
        p = agent.plan("Podsumuj PDF", "", False)
        with (
            patch.object(agent.time, "monotonic", return_value=float("inf")),
            self.assertRaises(ValueError),
        ):
            agent.take(p["token"])

    def test_strict(self):
        self.assertEqual(
            self.post("confirm", token="x", approve="true").status_code, 422
        )
        self.assertEqual(
            self.post("confirm", token="x", approve=True, name="foo").status_code, 422
        )

    def test_mutation(self):
        path = files.ROOT / "extra.csv"
        path.write_bytes(b"a")
        try:
            p = agent.plan("Zrób raport dzienny", path.name, False)
            path.write_bytes(b"b")
            self.assertEqual(
                self.post("confirm", token=p["token"], approve=True).status_code, 400
            )
        finally:
            path.unlink()

    def test_live_mcp(self):
        for k, expected in [
            ("today", "250.50"),
            ("excel", "Wiele walut"),
            ("pdf", "Settlement review"),
            ("latest", "raport.xlsx"),
        ]:
            p = self.post("plan", text=agent.COMMANDS[k][0]).json()
            r = self.post("confirm", token=p["token"], approve=True)
            self.assertIn(expected, r.json().get("text", ""), r.text)
            self.assertEqual(
                self.post("confirm", token=p["token"], approve=True).status_code, 400
            )

    def test_launch(self):
        with (
            patch.object(agent, "code_path", return_value="Code.exe"),
            patch.object(agent.subprocess, "Popen") as run,
        ):
            p = agent.plan("Otwórz VS Code", "", False)
            run.assert_not_called()
            asyncio.run(agent.execute(agent.take(p["token"])))
            run.assert_called_once_with(
                ["Code.exe", "--new-window", "--disable-extensions"], shell=False
            )

    def test_local_summary_fallback(self):
        with (
            patch.dict(os.environ, ECHO_MODEL="test"),
            patch.object(agent, "summarize", AsyncMock(side_effect=ValueError)),
            patch.object(
                agent, "inspect", AsyncMock(return_value={"pages": ["[s. 1] Test"]})
            ),
        ):
            p = agent.plan("Podsumuj PDF", "", True)
            self.assertIn(
                "Ollama niedostępna", asyncio.run(agent.execute(agent.take(p["token"])))
            )

    def test_csv_errors(self):
        head = b"id,date,currency,amount,status\n"
        row = b"x,2026-03-01,USD,3.10,FAILED\n"
        for raw in [head + row + row, head + row.replace(b"3.10", b"NaN"), b"bad"]:
            with self.assertRaises(ValueError):
                files.report(raw, "2026-03-01")

    def test_groups(self):
        text = files.report(
            (files.ROOT / "transakcje.csv").read_bytes(), date.today().isoformat()
        )
        self.assertIn("EUR · SETTLED · 2 szt. · 1,200.00", text)
        self.assertIn("USD · FAILED", text)
        self.assertIn("transakcje: 5", text)

    def test_silence(self):
        with self.assertRaises(ValueError):
            speech.transcribe(bytes(16000))

    def test_audio_only_transcribes(self):
        with (
            patch.object(speech, "transcribe", return_value="Otwórz VS Code"),
            patch.object(agent, "plan") as prepare,
        ):
            r = self.client.post(
                "/api/speech",
                headers={**self.headers, "Content-Type": "application/octet-stream"},
                content=bytes(18000),
            )
            self.assertEqual(r.json(), {"text": "Otwórz VS Code"})
            prepare.assert_not_called()
