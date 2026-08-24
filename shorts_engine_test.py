import json
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from engine.evidence import migrate_evidence_records, source_quality_score
from engine.production.asset_manager import collect_asset_requests, register_asset
from engine.production.alignment import align_narration
from engine.production.captions import build_caption_cues, write_ass
from engine.production.narration import probe_audio_duration
from engine.production.renderer import render_video
from engine.production.timing import align_scene_timing, build_word_timestamps
from engine.production.timeline import build_scene_timeline
from engine.production.video_qc import technical_video_qc
from engine.project_manager import approve_script, create_project, select_angle, select_hook, transition_project
from engine.validation import validate_project
from engine import cli


class ShortsEngineTests(unittest.TestCase):
    def test_render_cli_maps_v021_arguments_without_requiring_narration_file(self):
        with patch.object(cli, "run_production", return_value={"status": "mocked"}) as render:
            with patch("sys.argv", [
                "hermes-shorts", "render", "projects/demo",
                "--narration", "/tmp/narration.wav",
                "--caption-style", "cyber",
                "--visual-style", "cyber-documentary",
                "--alignment", "/tmp/alignment.json",
                "--approve-generated-fallbacks",
            ]):
                cli.main()

        render.assert_called_once_with(
            Path("projects/demo"),
            Path("/tmp/narration.wav"),
            caption_style="cyber",
            allow_generated_fallback=True,
            visual_style="cyber-documentary",
            alignment_path=Path("/tmp/alignment.json"),
        )

    def test_create_project_generates_isolated_project_with_required_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = create_project("Deepfake scam", Path(tmp))
            self.assertTrue(project.path.is_dir())
            self.assertEqual(project.status, "DISCOVERY")
            self.assertEqual(json.loads((project.path / "project.json").read_text())["topic"], "Deepfake scam")
            self.assertEqual(json.loads((project.path / "project.json").read_text())["youtube_video_id"], None)
            self.assertTrue((project.path / "output").is_dir())

    def test_transition_rejects_skipping_editorial_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = create_project("Topic", Path(tmp))
            with self.assertRaises(ValueError):
                transition_project(project.path, "SCRIPTING")

    def test_editorial_gates_are_explicit_and_selection_persists_without_manual_json_editing(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = create_project("Topic", Path(tmp))
            transition_project(project.path, "RESEARCHING")
            transition_project(project.path, "FACT_CHECK")
            transition_project(project.path, "ANGLE_REVIEW")
            (project.path / "ideas.json").write_text(json.dumps({
                "angles": [{"id": "A01", "title": "Human consequence"}],
                "hooks": [{"id": "H01", "text": "The call was fake.", "type": "reveal"}],
                "claims": []
            }))
            select_angle(project.path, "A01")
            self.assertEqual(json.loads((project.path / "project.json").read_text())["angle_id"], "A01")
            self.assertEqual(json.loads((project.path / "project.json").read_text())["status"], "HOOK_REVIEW")
            select_hook(project.path, "H01")
            selected = json.loads((project.path / "ideas.json").read_text())["hooks"][0]
            metadata = json.loads((project.path / "project.json").read_text())
            self.assertTrue(selected["selected"])
            self.assertEqual(metadata["hook_id"], "H01")
            self.assertEqual(metadata["status"], "SCRIPTING")

    def test_script_review_requires_explicit_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = create_project("Topic", Path(tmp))
            for status in ("RESEARCHING", "FACT_CHECK", "ANGLE_REVIEW", "HOOK_REVIEW", "SCRIPTING"):
                transition_project(project.path, status)
            with self.assertRaises(ValueError):
                transition_project(project.path, "STORYBOARD")
            transition_project(project.path, "SCRIPT_REVIEW")
            transition_project(project.path, "STORYBOARD")

    def test_qc_separates_deterministic_and_editorial_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = create_project("Topic", Path(tmp))
            report = validate_project(project.path)
            self.assertIn("deterministic_qc", report)
            self.assertIn("editorial_qc", report)
            self.assertEqual(report["deterministic_qc"]["status"], "FAIL")
            self.assertEqual(report["editorial_qc"]["status"], "PENDING")
            self.assertEqual(report["final_status"], "FAIL")

    def test_validation_fails_unverified_claim_presented_as_fact(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = create_project("Topic", Path(tmp))
            (project.path / "sources.json").write_text(json.dumps([{
                "title": "A source", "url": "https://example.com/source",
                "publisher": "Example", "published_at": "2026-01-01",
                "source_type": "news", "retrieved_at": "2026-01-02"
            }]))
            (project.path / "ideas.json").write_text(json.dumps({"claims": [{
                "id": "C01", "claim": "An unsupported fact", "status": "unverified",
                "evidence": [], "confidence": "low", "presented_as_fact": True
            }]}))
            report = validate_project(project.path)
            self.assertEqual(report["status"], "FAIL")
            self.assertTrue(any("unverified" in issue.lower() for issue in report["issues"]))

    def test_snippet_only_source_cannot_verify_high_confidence_claim(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = create_project("Source integrity", Path(tmp))
            source = {
                "id": "S01", "title": "RSS preview", "url": "https://news.google.com/rss/item",
                "canonical_url": "https://publisher.example/story", "publisher": "Aggregator",
                "published_at": "2026-01-01", "source_type": "rss_snippet",
                "discovery_method": "google_news_rss", "retrieval_status": "snippet_only",
                "is_aggregator": True, "content_verified": False, "retrieved_at": "2026-01-02"
            }
            (project.path / "sources.json").write_text(json.dumps([source]))
            (project.path / "ideas.json").write_text(json.dumps({"claims": [{
                "id": "C01", "claim": "A fact", "status": "verified", "confidence": "high",
                "evidence": [{"source_id": "S01", "support": "direct", "evidence_type": "snippet", "location": "headline"}],
                "presented_as_fact": True
            }]}))
            report = validate_project(project.path)
            self.assertEqual(report["deterministic_qc"]["status"], "FAIL")
            self.assertTrue(any("snippet" in issue.lower() or "qualifying" in issue.lower() for issue in report["issues"]))

    def test_orphan_evidence_source_id_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = create_project("Evidence trace", Path(tmp))
            (project.path / "sources.json").write_text(json.dumps([{
                "id": "S01", "title": "Publisher", "url": "https://publisher.example/story",
                "canonical_url": "https://publisher.example/story", "publisher": "Publisher",
                "published_at": "2026-01-01", "source_type": "security_advisory",
                "discovery_method": "direct", "retrieval_status": "retrieved",
                "is_aggregator": False, "content_verified": True, "retrieved_at": "2026-01-02"
            }]))
            (project.path / "ideas.json").write_text(json.dumps({"claims": [{
                "id": "C01", "claim": "A fact", "status": "verified", "confidence": "high",
                "evidence": [{"source_id": "S99", "support": "direct", "evidence_type": "security_advisory"}],
                "presented_as_fact": True
            }]}))
            report = validate_project(project.path)
            self.assertTrue(any("source_id" in issue for issue in report["issues"]))

    def test_retrieved_direct_source_supports_verified_claim_in_mixed_claim_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = create_project("Mixed evidence", Path(tmp))
            (project.path / "sources.json").write_text(json.dumps([{
                "id": "S01", "title": "Official advisory", "url": "https://security.example/advisory",
                "canonical_url": "https://security.example/advisory", "publisher": "Security Team",
                "published_at": "2026-01-01", "source_type": "security_advisory",
                "discovery_method": "direct", "retrieval_status": "retrieved",
                "is_aggregator": False, "content_verified": True, "retrieved_at": "2026-01-02"
            }]))
            (project.path / "ideas.json").write_text(json.dumps({"claims": [
                {"id": "C01", "claim": "A supported fact", "status": "verified", "confidence": "high", "evidence": [{"source_id": "S01", "support": "direct", "evidence_type": "security_advisory", "location": "section 1"}], "presented_as_fact": True},
                {"id": "C02", "claim": "An unresolved rumor", "status": "unverified", "confidence": "low", "evidence": [], "presented_as_fact": False}
            ]}))
            report = validate_project(project.path)
            self.assertEqual(report["deterministic_qc"]["status"], "PASS")

    def test_legacy_evidence_migration_downgrades_rss_sources(self):
        sources = [{"title": "RSS", "url": "https://news.google.com/rss/item", "publisher": "RSS", "source_type": "rss"}]
        claims = [{"id": "C01", "claim": "A fact", "status": "verified", "confidence": "high", "evidence": [sources[0]["url"]]}]
        migrated_sources, migrated_claims = migrate_evidence_records(sources, claims)
        self.assertEqual(migrated_sources[0]["retrieval_status"], "snippet_only")
        self.assertEqual(migrated_claims[0]["status"], "partially_verified")
        self.assertEqual(migrated_claims[0]["evidence"][0]["source_id"], "S01")

    def test_source_quality_is_editorial_heuristic_not_boolean_certification(self):
        self.assertEqual(source_quality_score({"source_type": "security_advisory", "retrieval_status": "retrieved"}), 5)
        self.assertEqual(source_quality_score({"source_type": "rss", "retrieval_status": "snippet_only"}), 1)

    def test_production_states_are_explicit_and_revision_can_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = create_project("Production states", Path(tmp))
            for status in ("RESEARCHING", "FACT_CHECK", "ANGLE_REVIEW", "HOOK_REVIEW", "SCRIPTING", "SCRIPT_REVIEW", "STORYBOARD", "READY_FOR_PRODUCTION"):
                transition_project(project.path, status)
            for status in ("ASSET_RESOLUTION", "NARRATION", "TIMING", "COMPOSITING", "RENDERING", "VIDEO_QC", "READY_FOR_REVIEW", "REVISION_REQUIRED"):
                transition_project(project.path, status)
            self.assertEqual(json.loads((project.path / "project.json").read_text())["status"], "REVISION_REQUIRED")

    def test_asset_manager_requires_provenance_and_does_not_hide_missing_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = create_project("Asset provenance", Path(tmp))
            (project.path / "storyboard.json").write_text(json.dumps({"scenes": [{
                "id": "S01", "asset_required": True, "asset_query": "licensed map", "visual_purpose": "context"
            }]}))
            requests = collect_asset_requests(project.path)
            self.assertEqual(requests[0]["asset_required"], True)
            with self.assertRaises(ValueError):
                register_asset(project.path, {"asset_id": "AS01", "file": "assets/source/map.png", "origin": "", "license": "", "source_url": "", "usage": "S01", "verified": False})

    def test_word_timing_and_caption_output_are_safe_area_aware(self):
        words = build_word_timestamps("Everyone on this call was fake.", 2.0)
        self.assertAlmostEqual(words[-1]["end"], 2.0, places=2)
        cues = build_caption_cues(words, max_chars=24, style="documentary")
        self.assertTrue(cues)
        self.assertTrue(all(cue["y"] >= 1500 for cue in cues))
        with tempfile.TemporaryDirectory() as tmp:
            ass = write_ass(cues, Path(tmp) / "captions.ass")
            self.assertTrue(ass.exists())
            self.assertIn("Dialogue:", ass.read_text())

    def test_storyboard_builds_declarative_scene_composition_layers(self):
        scenes = [{
            "id": "S03", "start_estimate": 0.0, "end_estimate": 3.0,
            "narration": "The diagram explains the gap.", "visual_type": "diagram",
            "visual_description": "CFO to apparent colleagues", "on_screen_text": "VERIFY",
            "source_reference": ["C02"], "motion": "Slow scan across nodes"
        }]
        timeline = build_scene_timeline(scenes, [{"id": "S03", "start": 0.2, "end": 3.4}], style="cyber-documentary")
        self.assertEqual(timeline[0]["scene"], "S03")
        self.assertEqual(timeline[0]["start"], 0.2)
        self.assertEqual(timeline[0]["end"], 3.4)
        self.assertEqual([layer["type"] for layer in timeline[0]["composition"]], ["background", "diagram", "caption", "source_citation"])
        self.assertEqual(timeline[0]["camera"]["type"], "pan")

    def test_external_word_alignment_replaces_deterministic_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            alignment = Path(tmp) / "alignment.json"
            alignment.write_text(json.dumps({"words": [
                {"word": "AI", "start": 0.0, "end": 0.18},
                {"word": "CFO", "start": 0.18, "end": 0.62}
            ]}))
            result = align_narration("AI CFO", 1.0, alignment)
            self.assertEqual(result["method"], "external")
            self.assertEqual(result["words"][1]["end"], 0.62)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg and FFprobe required")
    def test_ffmpeg_renderer_produces_vertical_video_with_audio(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            audio = root / "narration.wav"
            subprocess.run([
                "ffmpeg", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=1.5", "-ar", "48000", "-ac", "1", str(audio)
            ], check=True, capture_output=True)
            duration = probe_audio_duration(audio)
            words = build_word_timestamps("A verified production test.", duration)
            cues = build_caption_cues(words)
            captions = write_ass(cues, root / "captions.ass")
            output = render_video(root, audio, captions, root / "renders" / "final.mp4", duration)
            report = technical_video_qc(output, expected_width=1080, expected_height=1920)
            self.assertEqual(report["status"], "PASS")
            self.assertTrue(output.exists())


if __name__ == "__main__":
    unittest.main()
