"""Safe Python fixture for the SAST benchmark: must produce zero findings."""

import hashlib
import json
import subprocess


def echo(text):
    """Run a fixed command with an argument list and shell disabled."""
    subprocess.run(["echo", text], shell=False, check=False)


def digest(text):
    """Use a strong hash algorithm."""
    return hashlib.sha256(text.encode()).hexdigest()


def parse(text):
    """Use a safe serializer."""
    return json.loads(text)
