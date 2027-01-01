#!/usr/bin/env python3
"""Static integration and scope checks; JVM tests cover the pure policies and coroutine pipeline."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(sys.argv.pop(1)).resolve()
JAVA = ROOT / "app/src/main/java/eu/kanade"
MANIFEST = Path(__file__).resolve().parents[1] / "overlay/nimi-engine-phase3-manifest.json"


class NimiEngineReviewTest(unittest.TestCase):
    def test_engine_only_paths_and_application_change(self):
        expected = set(json.loads(MANIFEST.read_text()))
        changed = set(subprocess.check_output(
            ["git", "diff", "--name-only", "HEAD^", "HEAD"], cwd=ROOT, text=True,
        ).splitlines())
        self.assertEqual(expected, changed)
        app_path = "app/src/main/java/eu/kanade/tachiyomi/App.kt"
        before = subprocess.check_output(["git", "show", f"HEAD^:{app_path}"], cwd=ROOT, text=True)
        after = (ROOT / app_path).read_text()
        self.assertEqual(
            before.replace(".maxSizePercent(context, limits.cachePercent / 100.0)",
                           ".maxSizeBytes(NimiEngine.coverCacheBytes(context, limits))"),
            after,
        )

    def test_both_searches_bound_entire_pipeline_and_preserve_cancellation(self):
        engine = (JAVA / "tachiyomi/data/engine/BoundedSourceSearch.kt").read_text()
        self.assertIn("repeat(minOf(sources.size, slots))", engine)
        self.assertIn("nextIndex.getAndIncrement()", engine)
        self.assertIn("ensureActive()", engine)
        for kind in ("Anime", "Manga"):
            path = JAVA / f"tachiyomi/ui/browse/{kind.lower()}/source/globalsearch/{kind}SearchScreenModel.kt"
            content = path.read_text()
            self.assertIn("val slots = NimiEngine.current(Injekt.get<Application>()).searchSlots", content)
            self.assertIn("BoundedSourceSearch.run(sources, slots)", content)
            pipeline = content.split("BoundedSourceSearch.run(sources, slots)", 1)[1].split("private fun updateItems", 1)[0]
            self.assertIn(f"source.getSearch{kind}", pipeline)
            self.assertIn(f"networkToLocal{kind}.await", pipeline)
            self.assertIn(f"updateItem(source, {kind}SearchItemResult.Success(titles))", pipeline)
            self.assertIn("ensureActive()", pipeline.split("catch (e: Exception)", 1)[1])
            self.assertNotIn("Semaphore(", pipeline)
            self.assertNotIn("async {", pipeline)
            self.assertIn("searchJob?.cancel()", content)

    def test_cache_is_bounded_by_app_heap_and_mode(self):
        engine = (JAVA / "tachiyomi/data/engine/NimiEngine.kt").read_text()
        self.assertIn("minOf(configuredHeap, runtimeHeap)", engine)
        self.assertIn("minOf(fraction, cacheCapMiB * MEBIBYTE)", engine)
        self.assertIn("manager?.largeMemoryClass", engine)
        self.assertIn("manager?.memoryClass", engine)
        settings = (JAVA / "presentation/more/settings/screen/NimiEngineCard.kt").read_text()
        self.assertIn("NimiEngine.coverCacheBytes(context, limits)", settings)
        resources = ET.parse(ROOT / "app/src/main/res/values/nimivue_engine.xml").getroot()
        limits = next(s.text for s in resources if s.get("name") == "nimi_engine_limits")
        self.assertIn("%2$d MiB", limits)
        self.assertIn("parallel sources", limits)


if __name__ == "__main__":
    unittest.main()
