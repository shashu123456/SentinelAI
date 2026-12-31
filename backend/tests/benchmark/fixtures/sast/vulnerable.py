"""Deliberately vulnerable Python fixture for the SAST benchmark."""

import hashlib
import os
import pickle
import subprocess


def run_user_command(user_cmd):
    """Command injection through two different call styles."""
    os.system(f"echo {user_cmd}")
    return subprocess.run(user_cmd, shell=True)


def hash_value(value):
    """Weak hash algorithm."""
    return hashlib.md5(value.encode()).hexdigest()


def load_object(blob):
    """Unsafe deserialization."""
    return pickle.loads(blob)
