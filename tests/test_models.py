"""Tests for the Transformers model catalogue, downloads and the local provider."""
from __future__ import annotations

import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

_TMP = tempfile.TemporaryDirectory()
os.environ["KINDORA_HOME"] = _TMP.name

from kindora import downloader, models, providers  # noqa: E402

FILES = [("config.json", 2), ("tokenizer_config.json", 2), ("model.safetensors", 200)]


class FakeStream:
    def __init__(self, body: bytes, status: int = 200, headers: dict | None = None) -> None:
        self.body = body
        self.status_code = status
        self.headers = headers if headers is not None else {"Content-Length": str(len(body))}

    def __enter__(self) -> "FakeStream":
        return self

    def __exit__(self, *args) -> bool:
        return False

    def iter_content(self, size: int):
        for start in range(0, len(self.body), size):
            yield self.body[start : start + size]


def fake_files(_item, _token):
    return FILES


def fake_get(url, **kwargs):
    if url.endswith("model.safetensors"):
        return FakeStream(b"x" * 200)
    return FakeStream(b"{}" * 1)


class FakeModelInfo:
    """Stands in for the Hugging Face model API's JSON answer."""

    def __init__(self, siblings: list[tuple[str, int]], gated: bool = False) -> None:
        self.status_code = 200
        self._payload = {
            "gated": gated,
            "siblings": [{"rfilename": name, "size": size} for name, size in siblings],
        }

    def json(self):
        return self._payload


class FakeError:
    def __init__(self, status: int) -> None:
        self.status_code = status

    def json(self):
        raise ValueError("not json")


class ModelCatalogTests(unittest.TestCase):
    def test_order_and_repos(self) -> None:
        self.assertEqual(models.ORDER[0], "smol135")
        self.assertEqual(models.ORDER[-1], "mistral")
        self.assertEqual(len(models.ORDER), len(set(models.ORDER)))
        for model_id in models.ORDER:
            item = models.CATALOG[model_id]
            self.assertIn("/", item["repo"])
            self.assertGreater(item["size_mb"], 0)
            self.assertGreaterEqual(item["need_gb"], 2)
            self.assertLessEqual(item["need_gb"], max(models.TIERS))
            self.assertIn(item["need_gb"], range(2, 19))
            self.assertIn(item["quality"], range(1, 6))
            self.assertIn(item["speed"], range(1, 6))

    def test_every_tier_has_models(self) -> None:
        split = {row["tier"]: row["ids"] for row in models.tier_split()}
        self.assertEqual(list(split), models.TIERS)
        self.assertEqual(split[2], ["smol135", "smol360"])
        for tier in models.TIERS:
            self.assertTrue(split[tier], f"no models for {tier} GB")
            for model_id in split[tier]:
                self.assertLessEqual(models.CATALOG[model_id]["need_gb"], tier)

    def test_recommend_follows_specs(self) -> None:
        self.assertEqual(models.recommend({"mem_gb": 2, "cores": 2})["id"], "smol360")
        self.assertEqual(models.recommend({"mem_gb": 4, "cores": 2})["id"], "smol360")
        self.assertEqual(models.recommend({"mem_gb": 8, "cores": 4})["id"], "standard")
        self.assertEqual(models.recommend({"mem_gb": 12, "cores": 4})["id"], "qwen3-4b")
        self.assertEqual(models.recommend({"mem_gb": 16, "cores": 8})["id"], "qwen3-4b")
        # A slow CPU does not get the biggest model.
        self.assertNotEqual(models.recommend({"mem_gb": 32, "cores": 1})["id"], "mistral")
        self.assertIn("fits best", models.recommend({"mem_gb": 24, "cores": 8})["reason"])

    def test_recommendment_always_fits(self) -> None:
        for mem in (1, 2, 3, 4, 6, 8, 12, 16, 32):
            for cores in (1, 2, 4, 8):
                pick = models.recommend({"mem_gb": mem, "cores": cores})
                item = models.CATALOG[pick["id"]]
                if pick["id"] != "smol135":
                    self.assertLessEqual(item["need_gb"], mem)
                self.assertIn(pick["id"], models.ORDER)

    def test_sizes_for_marks_what_fits(self) -> None:
        rows = {row["id"]: row for row in models.sizes_for(8, 8)}
        self.assertTrue(rows["standard"]["fits"])
        self.assertFalse(rows["mistral"]["fits"])
        self.assertEqual(len(rows), len(models.ORDER))

    def test_system_specs(self) -> None:
        specs = models.system_specs()
        self.assertGreaterEqual(specs["cores"], 1)
        self.assertGreater(specs["mem_gb"], 0)


class RemoteFilesTests(unittest.TestCase):
    def test_sharded_weights_replace_the_single_copy(self) -> None:
        api = FakeModelInfo(
            [
                (".gitattributes", 0),
                ("config.json", 700),
                ("consolidated.safetensors", 13_825_000_000),
                ("model-00001-of-00003.safetensors", 4_720_000_000),
                ("model-00002-of-00003.safetensors", 4_768_000_000),
                ("model-00003-of-00003.safetensors", 4_336_000_000),
                ("model.safetensors.index.json", 25_000),
                ("tokenizer.model", 500_000),
                ("model.gguf", 4_000_000_000),
            ]
        )
        with mock.patch.object(downloader.requests, "get", lambda *a, **k: api):
            files = downloader._remote_files(models.CATALOG["mistral"], "")
        names = [name for name, _ in files]
        self.assertNotIn("consolidated.safetensors", names)
        self.assertNotIn("model.gguf", names)
        self.assertNotIn(".gitattributes", names)
        self.assertIn("model-00001-of-00003.safetensors", names)
        self.assertIn("config.json", names)
        self.assertIn("tokenizer.model", names)

    def test_single_file_repos_keep_their_weights(self) -> None:
        api = FakeModelInfo([("config.json", 700), ("model.safetensors", 260_000_000)])
        with mock.patch.object(downloader.requests, "get", lambda *a, **k: api):
            files = downloader._remote_files(models.CATALOG["smol135"], "")
        self.assertEqual([n for n, _ in files], ["config.json", "model.safetensors"])

    def test_listing_needs_only_requests(self) -> None:
        """The listing must not import the Transformers stack."""
        item = models.CATALOG["smol135"]
        real_import = __import__

        def guard(name, *args, **kwargs):
            self.assertNotIn(name, ("huggingface_hub", "transformers", "torch"))
            return real_import(name, *args, **kwargs)

        api = FakeModelInfo([("config.json", 700), ("model.safetensors", 260_000_000)])
        with mock.patch.object(downloader.requests, "get", lambda *a, **k: api), mock.patch(
            "builtins.__import__", guard
        ):
            files = downloader._remote_files(item, "")
        self.assertEqual(len(files), 2)

    def test_a_missing_model_says_so(self) -> None:
        with mock.patch.object(downloader.requests, "get", lambda *a, **k: FakeError(404)):
            with self.assertRaises(downloader.DownloadError) as caught:
                downloader._remote_files(models.CATALOG["smol135"], "")
        self.assertIn("did not find this model", str(caught.exception))

    def test_a_refused_model_says_so(self) -> None:
        with mock.patch.object(downloader.requests, "get", lambda *a, **k: FakeError(403)):
            with self.assertRaises(downloader.DownloadError) as caught:
                downloader._remote_files(models.CATALOG["smol135"], "")
        self.assertIn("refused", str(caught.exception))


class DownloadTests(unittest.TestCase):
    def setUp(self) -> None:
        for model_id in models.ORDER:
            models.remove(models.CATALOG[model_id])

    def test_download_writes_files_and_reports_progress(self) -> None:
        item = models.CATALOG["light"]
        seen = []
        with mock.patch.object(downloader, "_remote_files", fake_files), mock.patch.object(
            downloader.requests, "get", fake_get
        ), mock.patch.object(models, "MIN_SIZE", 8):
            folder = downloader.download(item, on_progress=seen.append)
            self.assertTrue(models.is_installed(item))
        self.assertTrue((folder / "model.safetensors").exists())
        self.assertEqual((folder / "model.safetensors").stat().st_size, 200)
        self.assertTrue(seen[-1]["done"])
        self.assertGreater(seen[-1]["received"], 0)

    def test_resume_sends_range(self) -> None:
        item = models.CATALOG["light"]
        target = models.path_for(item)
        target.mkdir(parents=True, exist_ok=True)
        (target / "config.json").write_bytes(b"{}")
        (target / "tokenizer_config.json").write_bytes(b"{}")
        (target / "model.safetensors.part").write_bytes(b"x" * 100)
        calls = {}

        def fake_part_get(url, **kwargs):
            if url.endswith("model.safetensors"):
                calls["headers"] = kwargs.get("headers", {})
                return FakeStream(b"x" * 100, status=206, headers={"Content-Length": "100"})
            return FakeStream(b"{}")

        with mock.patch.object(downloader, "_remote_files", fake_files), mock.patch.object(
            downloader.requests, "get", fake_part_get
        ), mock.patch.object(models, "MIN_SIZE", 8):
            downloader.download(item)
        self.assertEqual(calls["headers"].get("Range"), "bytes=100-")
        self.assertEqual((target / "model.safetensors").stat().st_size, 200)

    def test_cancel_stops_the_download(self) -> None:
        item = models.CATALOG["light"]
        cancel = threading.Event()
        cancel.set()
        with mock.patch.object(downloader, "_remote_files", fake_files), mock.patch.object(
            downloader.requests, "get", fake_get
        ), mock.patch.object(models, "MIN_SIZE", 8):
            with self.assertRaises(downloader.DownloadCancelled):
                list(downloader.iter_download(item, cancel=cancel))

    def test_not_found_message(self) -> None:
        item = models.CATALOG["light"]
        with mock.patch.object(downloader, "_remote_files", fake_files), mock.patch.object(
            downloader.requests, "get", lambda *a, **k: FakeStream(b"", status=404)
        ):
            with self.assertRaises(downloader.DownloadError) as ctx:
                list(downloader.iter_download(item))
        self.assertIn("not found", str(ctx.exception))

    def test_job_finishes_in_the_background(self) -> None:
        item = models.CATALOG["light"]
        with mock.patch.object(downloader, "_remote_files", fake_files), mock.patch.object(
            downloader.requests, "get", fake_get
        ), mock.patch.object(models, "MIN_SIZE", 8):
            job = downloader.DownloadJob(item).start()
            job.thread.join(15)
        self.assertTrue(job.done)
        self.assertIsNone(job.error)
        self.assertEqual(job.percent, 1.0)

    def test_delete_removes_the_folder(self) -> None:
        item = models.CATALOG["light"]
        with mock.patch.object(downloader, "_remote_files", fake_files), mock.patch.object(
            downloader.requests, "get", fake_get
        ), mock.patch.object(models, "MIN_SIZE", 8):
            downloader.download(item)
        self.assertTrue(models.path_for(item).exists())
        models.remove(item)
        self.assertFalse(models.path_for(item).exists())

    def test_a_half_written_folder_is_not_installed(self) -> None:
        item = models.CATALOG["light"]
        target = models.path_for(item)
        target.mkdir(parents=True, exist_ok=True)
        for name in models.REQUIRED_FILES:
            (target / name).write_text("{}", encoding="utf-8")
        (target / "model.safetensors").write_bytes(b"x" * 200)
        with mock.patch.object(models, "MIN_SIZE", 8):
            # The small files can land first; without the marker it is not ready.
            self.assertFalse(models.is_installed(item))
            models.mark_installed(target)
            self.assertTrue(models.is_installed(item))
            (target / "model.safetensors.part").write_bytes(b"x")
            self.assertFalse(models.is_installed(item))


class LocalProviderTests(unittest.TestCase):
    def test_configured_needs_a_downloaded_model(self) -> None:
        cfg = {"provider": "local", "local_model": "light"}
        with mock.patch.object(models, "chosen", lambda _s: None):
            self.assertIsNone(providers.configured(cfg))
        with mock.patch.object(models, "chosen", lambda _s: {"path": "C:/model", "name": "Kindora Light", "id": "light"}):
            self.assertEqual(providers.configured(cfg), "local")
            self.assertEqual(providers.label("local"), "Local model")

    def test_stream_uses_the_transformers_runner(self) -> None:
        cfg = {"provider": "local", "local_model": "light"}
        with mock.patch.object(models, "chosen", lambda _s: {"path": "C:/model", "name": "Kindora Light", "id": "light"}), mock.patch.object(
            providers.local_runner, "stream", lambda *a, **k: iter(["Hel", "lo"])
        ):
            self.assertEqual("".join(providers.stream(cfg, [{"role": "user", "content": "hi"}])), "Hello")

    def test_runner_error_becomes_provider_error(self) -> None:
        cfg = {"provider": "local", "local_model": "light"}

        def boom(*_a, **_k):
            raise providers.local_runner.LocalModelError("runner missing")
            yield  # pragma: no cover

        with mock.patch.object(models, "chosen", lambda _s: {"path": "C:/model", "name": "Kindora Light", "id": "light"}), mock.patch.object(
            providers.local_runner, "stream", boom
        ):
            with self.assertRaises(providers.ProviderError):
                list(providers.stream(cfg, [{"role": "user", "content": "hi"}]))


if __name__ == "__main__":
    unittest.main()
