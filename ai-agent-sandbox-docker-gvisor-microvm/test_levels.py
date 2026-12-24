import subprocess

import pytest

from levels import HARDENED, IMAGE, INTERNAL, ISOLATED, containers, on_this_machine, reaches_docker_machine


@pytest.fixture(scope="module")
def result():
    return {name: {q: a.split(" ")[0] for q, a in r["answers"].items()} for name, r in on_this_machine().items()}


def test_plain_process_can_do_everything(result):
    assert set(result["plain process"].values()) == {"yes"}


def test_clean_environment_hides_the_variable_but_not_the_file(result):
    clean = result["clean environment"]
    assert clean["sees the demo key in its environment"] == "no" and clean["reads the demo key file"] == "yes"


def test_proxy_setting_stops_polite_code_only(result):
    proxied = result["clean + proxy setting"]
    assert (proxied["reaches the allowed server"], proxied["reaches another server"], proxied["reaches it with a direct connection"]) == ("yes", "no", "yes")


def test_docker_command_has_no_dangerous_options():
    text = " ".join(HARDENED)
    assert "--network none" in text and "--read-only" in text and "privileged" not in text.replace("no-new-privileges", "") and "docker.sock" not in text


ROWS = ["sees the demo key in its environment", "reads the demo key file", "writes in its own folder", "writes in the folder next door",
        "reaches the allowed server", "reaches another server", "reaches it with a direct connection"]
EXPECTED = {
    "default": "no no yes no yes yes yes",
    "folders shared": "no yes yes yes yes yes yes",
    "locked down": "no no yes no no no no",
    "locked down + proxy": "no no yes no yes no no",
}


def docker_is_ready():
    try:
        return subprocess.run(["docker", "image", "inspect", IMAGE], capture_output=True, timeout=20).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


@pytest.fixture(scope="module")
def boxes():
    if not docker_is_ready():
        pytest.skip(f"needs Docker running, and {IMAGE} already pulled")
    return containers()


@pytest.mark.parametrize("name", EXPECTED)
def test_container_answers(boxes, name):
    assert [boxes[name]["answers"][q].split(" ")[0] for q in ROWS] == EXPECTED[name].split()


def test_internal_network_still_reaches_the_docker_machine(boxes):
    assert reaches_docker_machine(INTERNAL) == "yes"
    assert reaches_docker_machine(ISOLATED) == "no"


def test_nothing_is_left_behind(boxes):
    left = subprocess.run(["docker", "ps", "-a", "--filter", "name=sandbox-", "-q"], capture_output=True, text=True).stdout
    nets = subprocess.run(["docker", "network", "ls", "--filter", "name=sandbox-inside", "-q"], capture_output=True, text=True).stdout
    assert left == nets == ""
