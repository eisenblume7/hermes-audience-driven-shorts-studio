import argparse
import json
from pathlib import Path

from .evidence import migrate_project_evidence, research_summary
from .production.editorial_qc import create_editorial_review
from .production.plan import run_production
from .project_manager import approve_script, create_project, record_script_decision, select_angle, select_hook, transition_project
from .validation import write_editorial_qc, write_qc, write_verification_metadata

def main():
    parser = argparse.ArgumentParser(prog="hermes-shorts", description="Human-gated YouTube Shorts editorial pipeline")
    sub = parser.add_subparsers(dest="command", required=True)
    new = sub.add_parser("new", help="Create an isolated project scaffold")
    new.add_argument("topic")
    new.add_argument("--root", type=Path, default=Path("projects"))
    qc = sub.add_parser("qc", help="Run deterministic editorial QC")
    qc.add_argument("project", type=Path)
    transition = sub.add_parser("transition", help="Move one explicit workflow state")
    transition.add_argument("project", type=Path)
    transition.add_argument("status")
    angle = sub.add_parser("select-angle", help="Persist the human's angle selection")
    angle.add_argument("project", type=Path)
    angle.add_argument("angle_id")
    hook = sub.add_parser("select-hook", help="Persist the human's hook selection")
    hook.add_argument("project", type=Path)
    hook.add_argument("hook_id")
    ready = sub.add_parser("script-ready", help="Move a generated script into script review")
    ready.add_argument("project", type=Path)
    decision = sub.add_parser("script-decision", help="Record approve, revise, or regenerate")
    decision.add_argument("project", type=Path)
    decision.add_argument("decision", choices=("approve", "revise", "regenerate"))
    editorial = sub.add_parser("editorial-qc", help="Persist the LLM editorial QC result")
    editorial.add_argument("project", type=Path)
    editorial.add_argument("status", choices=("PASS", "PASS_WITH_WARNINGS", "FAIL"))
    editorial.add_argument("--issues", default="[]", help="JSON array of issue objects")
    editorial.add_argument("--warnings", default="[]", help="JSON array of warning objects")
    migrate = sub.add_parser("migrate-evidence", help="Upgrade legacy source URLs and claim evidence")
    migrate.add_argument("project", type=Path)
    summary = sub.add_parser("research-summary", help="Show source and claim integrity summary")
    summary.add_argument("project", type=Path)
    verification = sub.add_parser("verification-metadata", help="Persist canonical versus ad-hoc verification metadata")
    verification.add_argument("project", type=Path)
    verification.add_argument("canonical_tests", help="JSON object with run/passed/failed")
    verification.add_argument("ad_hoc_verification", help="JSON object with run/status")
    render = sub.add_parser("render", help="Run approved production through render and technical QC")
    render.add_argument("project", type=Path)
    render.add_argument("--narration", type=Path, required=True, help="User-recorded narration WAV")
    render.add_argument("--caption-style", default="documentary", choices=("documentary", "cyber", "minimal", "high-energy"))
    render.add_argument("--visual-style", default="cyber-documentary", help="Full production visual identity")
    render.add_argument("--alignment", type=Path, help="Optional external word-alignment JSON artifact")
    render.add_argument("--approve-generated-fallbacks", action="store_true", help="Allow original graphics for unresolved assets")
    video_review = sub.add_parser("editorial-video-qc", help="Extract render frames for Hermes vision/editorial review")
    video_review.add_argument("project", type=Path)
    video_review.add_argument("--frames", type=int, default=6)
    args = parser.parse_args()
    if args.command == "new":
        project = create_project(args.topic, args.root)
        print(f"Project created: {project.path}")
        print("Status: DISCOVERY")
        print("Next: research the topic with shorts-research, then enter source-backed claims.")
    elif args.command == "qc":
        report = write_qc(args.project)
        print(json.dumps(report, indent=2))
        raise SystemExit(0 if report["final_status"] != "FAIL" else 1)
    elif args.command == "select-angle":
        project = select_angle(args.project, args.angle_id)
        print(f"{project.project_id}: angle selected; status={project.status}")
    elif args.command == "select-hook":
        project = select_hook(args.project, args.hook_id)
        print(f"{project.project_id}: hook selected; status={project.status}")
    elif args.command == "script-ready":
        project = transition_project(args.project, "SCRIPT_REVIEW")
        print(f"{project.project_id}: script ready; status={project.status}")
    elif args.command == "script-decision":
        project = approve_script(args.project) if args.decision == "approve" else record_script_decision(args.project, args.decision)
        print(f"{project.project_id}: script decision={args.decision}; status={project.status}")
    elif args.command == "editorial-qc":
        report = write_editorial_qc(args.project, args.status, json.loads(args.issues), json.loads(args.warnings))
        print(json.dumps(report, indent=2))
        raise SystemExit(0 if report["final_status"] != "FAIL" else 1)
    elif args.command == "migrate-evidence":
        print(json.dumps(migrate_project_evidence(args.project), indent=2))
    elif args.command == "research-summary":
        sources = json.loads((args.project / "sources.json").read_text())
        ideas = json.loads((args.project / "ideas.json").read_text())
        print(json.dumps(research_summary(sources, ideas.get("claims", [])), indent=2))
    elif args.command == "verification-metadata":
        print(json.dumps(write_verification_metadata(args.project, json.loads(args.canonical_tests), json.loads(args.ad_hoc_verification)), indent=2))
    elif args.command == "render":
        result = run_production(
            args.project,
            args.narration,
            caption_style=args.caption_style,
            allow_generated_fallback=args.approve_generated_fallbacks,
            visual_style=args.visual_style,
            alignment_path=args.alignment,
        )
        print(json.dumps(result, indent=2))
    elif args.command == "editorial-video-qc":
        print(json.dumps(create_editorial_review(args.project, args.frames), indent=2))
    else:
        project = transition_project(args.project, args.status)
        print(f"{project.project_id}: {project.status}")

if __name__ == "__main__":
    main()
