import json

import pytest

from supervisor_mirror.lanes import LANES, lane_of
from supervisor_mirror.workflow import HERE, build, load_instances, workflow_id

INSTANCES = load_instances()


@pytest.mark.parametrize("machine", INSTANCES)
def test_the_file_is_what_the_generator_writes(machine):
    text = (HERE / "workflows" / f"{machine.lower()}.json").read_text(encoding="utf-8")
    assert json.loads(text) == json.loads(json.dumps(build(INSTANCES[machine])))


def flow():
    return build(INSTANCES["BATI"])


def test_every_link_names_a_node_and_every_node_is_reached():
    made = flow()
    names = {node["name"] for node in made["nodes"]}
    links = {name: {link["node"] for output in spec["main"] for link in output}
             for name, spec in made["connections"].items()}
    assert set(links) <= names and set().union(*links.values()) <= names
    seen, todo = set(), ["Supervisor ADW Ended"]
    while todo:
        name = todo.pop()
        if name not in seen:
            seen.add(name)
            todo += links.get(name, ())
    assert names - seen == {"Read Me"}


def test_it_cannot_loop():
    made = flow()
    links = {name: {link["node"] for output in spec["main"] for link in output}
             for name, spec in made["connections"].items()}

    def walk(name, path):
        assert name not in path, f"loop at {name}"
        for nxt in links.get(name, ()):
            walk(nxt, [*path, name])
    walk("Supervisor ADW Ended", [])


def test_every_switch_has_one_output_for_each_rule_and_one_for_the_rest():
    made = flow()
    for node in made["nodes"]:
        if node["type"].endswith(".switch"):
            outputs = made["connections"][node["name"]]["main"]
            assert len(outputs) == len(node["parameters"]["rules"]["values"]) + 1 and all(outputs)


def test_a_failed_run_ends_the_execution_red_and_nothing_in_it_acts():
    kinds = {node["name"]: node["type"].split(".")[-1] for node in flow()["nodes"]}
    assert kinds["ADW Failed"] == kinds["ADW Never Finished"] == "stopAndError"
    assert set(kinds.values()) == {"webhook", "switch", "set", "stopAndError", "stickyNote"}


def test_the_webhook_answers_only_the_machine_itself():
    for machine, instance in INSTANCES.items():
        hook = next(node for node in build(instance)["nodes"] if node["type"].endswith("webhook"))
        assert hook["parameters"]["options"]["ipWhitelist"].split(",") == instance.allow
        assert workflow_id(machine) == build(instance)["id"]


def test_every_supervisor_adw_has_a_lane():
    scripts = {path.stem.removeprefix("adw_machine_") for path in HERE.parent.glob("adw_machine_*.py")}
    assert {name for name in scripts - {"mirror"} if lane_of(name) == "other"} == set()
    assert len({lane.node for lane in LANES}) == len(LANES)
