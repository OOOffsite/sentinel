#!/usr/bin/env python3
"""Build static fixture data and mirror the shared native UI for the website.

No renderer is extracted from HTML or reimplemented here. The shared component
module is mirrored byte-for-byte; its CSS root selector is scoped to the preview
host. --check needs only Python and validates every generated artifact.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "site/assets"
FIXTURE = ROOT / "site/fixtures/software-team-demo.json"
MOMENTS = (45000, 90000, 150000)
STATES = ("idle", "planning", "coding", "review", "testing", "syncing", "blocked", "offline", "unknown")


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def fictional_recording(fixture: dict) -> dict:
    """Expand a public authored example, independently of any application recording.

    Legacy event names and group IDs remain schema-compatible. Display labels,
    roles, assignments and milestones are fictional and belong to this fixture.
    """
    if fixture["schema"] != "sentinel.public-preview-fixture/1" or fixture["origin"] != "authored-fictional-software-team":
        raise ValueError("Expected an explicitly fictional public fixture")
    if tuple(moment["at_ms"] for moment in fixture["moments"]) != MOMENTS:
        raise ValueError("Public fixture must declare the three frozen moments")
    roster = []
    for team in fixture["teams"]:
        for role in fixture["roles"]:
            for index in range(role["count"]):
                seat = role["id"] if role["count"] == 1 else f"{role['id']}-{index + 1:02d}"
                roster.append({"team": team["id"], "seat": seat, "cell": role["cell"],
                               "runtime": ("codex" if team["lead"] == "Codex" else "claude-code") if seat == "lead"
                                          else ("codex" if len(roster) % 2 == 0 else "claude-code"),
                               "scope": f"Fictional {team['name'].lower()} workstream",
                               "role": f"Example {role['id']} for the public software-team demonstration."})
    events = []
    base_time = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def event(offset, kind, data):
        sequence = len(events) + 1
        timestamp = (base_time + timedelta(milliseconds=offset)).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        events.append({"specversion": "1.0", "id": f"public-demo-{sequence:06d}", "source": "urn:sentinel:public-preview",
                       "type": f"atlas.{kind}.v1", "time": timestamp, "datacontenttype": "application/json",
                       "atlasrun": fixture["scenario"]["id"], "atlasseq": sequence, "atlasorigin": "simulated",
                       "atlasoffset": offset, "data": data})

    for phase, moment in enumerate(fixture["moments"]):
        at = moment["at_ms"]
        for index, member in enumerate(roster):
            event(at - 4000, "agent.state", {"agent": f"{member['team']}.{member['seat']}",
                  "state": moment["states"][index % len(moment["states"])],
                  "mission": fixture["milestones"][(index + phase * 2) % len(fixture["milestones"])]["id"]})
        for member in roster:
            event(at - 3500, "agent.heartbeat", {"agent": f"{member['team']}.{member['seat']}"})
        for team in fixture["teams"]:
            event(at - 1800, "message.sent", {"agent": f"{team['id']}.lead", "target": f"{team['id']}.engineer-01",
                  "channel": "coordination", "message_id": f"demo-message-{phase}-{team['id']}"})
        for team in fixture["teams"]:
            event(at - 1500, "message.delivered", {"agent": f"{team['id']}.lead", "target": f"{team['id']}.engineer-01",
                  "message_id": f"demo-message-{phase}-{team['id']}"})
        for index, milestone in enumerate(moment["completed"]):
            agent = f"{fixture['teams'][index % len(fixture['teams'])]['id']}.tester-01"
            event(at - 1000, "build.completed", {"agent": agent, "mission": milestone, "result": "pass", "duration_ms": 12000})
            event(at - 1000, "task.transition", {"agent": agent, "mission": milestone, "state": "accepted"})
    return {"roster": roster, "backlog": fixture["milestones"],
            "scenarios": [{"version": "1.0.0", **fixture["scenario"], "events": events}]}


def kind(event: dict) -> str:
    return event["type"][6:-3]


def project(data: dict, at: int) -> dict:
    """Equivalent projection of the original blank/apply/advance reducer."""
    scenario = data["scenarios"][0]
    agents = {f"{r['team']}.{r['seat']}": {"state": "unknown", "mission": None,
              "heartbeat": None, "tx": 0, "rx": 0, "last": None, "lastPulse": None}
              for r in data["roster"]}
    tasks = {task["id"]: "queued" for task in data["backlog"]}
    incidents, sent, builds, events = {}, [], [], []
    cursor = 0
    for event in scenario["events"]:
        if event["atlasoffset"] > at:
            break
        d, k = event["data"], kind(event)
        agent = agents.get(d.get("agent"))
        if agent is not None and k != "agent.heartbeat":
            agent["last"], agent["lastPulse"] = event, event["atlasoffset"]
        if k == "agent.state":
            agent["state"] = d["state"]
            if d.get("mission") is not None:
                agent["mission"] = d["mission"]
        elif k == "agent.heartbeat":
            agent["heartbeat"] = event["atlasoffset"]
        elif k == "message.sent":
            agent["tx"] += 1
            sent.append(event)
        elif k == "message.delivered":
            agents[d["target"]]["rx"] += 1
        elif k == "task.transition":
            tasks[d["mission"]] = d["state"]
        elif k == "build.completed":
            builds.append(event)
        elif k == "incident.opened":
            incidents[d["incident_id"]] = event
        elif k == "incident.resolved":
            incidents.pop(d["incident_id"], None)
        elif k == "coverage.gap":
            for item in agents.values():
                item["state"] = "unknown"
        events.append(event)
        cursor = event["atlasseq"]
    counts = {state: sum(a["state"] == state for a in agents.values()) for state in STATES}
    return {"at": at, "agents": list(map(list, agents.items())), "incidents": list(map(list, incidents.items())),
            "sent": [e for e in sent if at - e["atlasoffset"] <= 2200],
            "events": [e for e in events if kind(e) != "agent.heartbeat"][-5:][::-1],
            "cursor": cursor, "summary": {"counts": counts,
            "accepted": sum(x == "accepted" for x in tasks.values()), "builds": len(builds),
            "passed": sum(e["data"]["result"] == "pass" for e in builds),
            "busy": len(agents) - sum(counts[k] for k in ("idle", "offline", "unknown", "blocked"))}}


def verify_projection(data: dict, snapshots: list[dict]) -> None:
    """Compare frozen fixtures with the actual shared pure simulation reducer."""
    program = """import fs from 'node:fs';
const {createModel,advanceModel,eventKind}=await import(process.argv[1]);
const data=JSON.parse(fs.readFileSync(0,'utf8'));
const states=['idle','planning','coding','review','testing','syncing','blocked','offline','unknown'];
const results=[45000,90000,150000].map(time=>{
 const m=advanceModel(createModel(data.roster,data.backlog),time,data.scenarios[0]);
 const counts=Object.fromEntries(states.map(state=>[state,[...m.agents.values()].filter(a=>a.state===state).length]));
 return {at:time,agents:[...m.agents],incidents:[...m.incidents],sent:m.sent.filter(e=>time-e.atlasoffset<=2200),
 events:m.events.filter(e=>eventKind(e)!=='agent.heartbeat').slice(-5).reverse(),cursor:m.cursor,
 summary:{counts,accepted:[...m.tasks.values()].filter(value=>value==='accepted').length,
 builds:m.builds.length,passed:m.builds.filter(e=>e.data.result==='pass').length,
 busy:data.roster.length-counts.idle-counts.offline-counts.unknown-counts.blocked}};
});
process.stdout.write(JSON.stringify(results));
"""
    result = subprocess.run(["node", "--input-type=module", "-e", program,
                             (ROOT / "web/assets/simulation-model.js").as_uri()],
                            input=json.dumps(data), text=True, capture_output=True, check=True)
    if json.loads(result.stdout) != snapshots:
        raise ValueError("Static fixtures differ from the shared simulation reducer")


def generate(check: bool) -> dict[str, str]:
    fixture_text = FIXTURE.read_text()
    fixture = json.loads(fixture_text)
    components = (ROOT / "web/assets/sentinel-elements.js").read_text()
    css = (ROOT / "web/assets/sentinel.css").read_text()
    reducer = (ROOT / "web/assets/simulation-model.js").read_text()
    if css.count(":root{") != 1:
        raise ValueError("Shared stylesheet root changed; review preview host scoping")
    data = fictional_recording(fixture)
    teams = fixture["teams"]
    scenario = data["scenarios"][0]
    assert len(data["roster"]) == 128 and len(teams) == 4
    assert scenario["duration_ms"] >= max(MOMENTS)
    assert all(event["atlasorigin"] == "simulated" for event in scenario["events"])
    snapshots = [project(data, at) for at in MOMENTS]
    if not check:
        verify_projection(data, snapshots)
    planned = [{"seat": f"{r['team']}.{r['seat']}", "team": r["team"], "runtime": r["runtime"]} for r in data["roster"]]
    fixtures = []
    for stale in (False, True):
        seats = []
        for team in teams:
            for index, seat in enumerate([r for r in planned if r["team"] == team["id"]][:4]):
                seats.append({"node_id": f"fixture-{team['id']}-{index+1}", "seat": seat["seat"],
                              "runtime": seat["runtime"], "presence": "unknown" if stale else "running",
                              "activity": "unknown" if stale else ("working" if index % 2 == 0 else "idle"),
                              "needs_input": "unknown", "sample_age_seconds": 120 if stale else 5})
        fixtures.append({"label": "Stale sample" if stale else "Fresh sample", "seats": seats,
                         "ttl_seconds": 90, "communication_available": False,
                         "history_completeness": "unknown", "origin": "synthetic-preview-fixture"})
    payload = {"provenance": {
        "fixture_sha256": digest(fixture_text), "fixture_schema": fixture["schema"],
        "recording_sha256": digest(json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)),
        "shared_component_sha256": digest(components), "shared_stylesheet_sha256": digest(css),
        "shared_reducer_sha256": digest(reducer),
        "renderer": "sentinel-constellation", "scenario": scenario["id"], "seed": scenario["seed"],
        "origin": fixture["origin"], "moments_ms": MOMENTS,
        "adaptations": ["shared component copied unchanged", "stylesheet :root scoped to :host",
                        "static fixture models; motion disabled; no runtime adapter loaded"]},
        "teams": teams, "roster": data["roster"], "planned": planned,
        "missions": [{"id": task["id"], "title": task["title"]} for task in data["backlog"]],
        "scenario": {key: value for key, value in scenario.items() if key != "events"},
        "snapshots": snapshots, "observed": fixtures}
    generated = "/* Generated by tools/build_product_preview.py; do not edit. */\n"
    generated += "window.SentinelProductPreviewData=" + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n"
    return {"product-preview-data.js": generated, "product-preview-elements.js": components,
            "product-preview-elements.css": css.replace(":root{", ":host{")}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify generated data and mirrored shared components with Python only")
    args = parser.parse_args()
    artifacts = generate(args.check)
    if args.check:
        stale = [name for name, contents in artifacts.items()
                 if not (ASSETS / name).exists() or (ASSETS / name).read_text() != contents]
        if stale:
            print("Product preview is stale: " + ", ".join(stale) + "; run python3 tools/build_product_preview.py", file=sys.stderr)
            return 1
        print("Product preview verified: shared component/style hashes and all frozen fixtures agree.")
    else:
        for name, contents in artifacts.items():
            if name.endswith(".js"):
                subprocess.run(["node", "--input-type=module", "--check", "-"], input=contents,
                               text=True, capture_output=True, check=True)
        for name, contents in artifacts.items():
            (ASSETS / name).write_text(contents)
        print("Generated static data and mirrored shared components: " + ", ".join(artifacts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
