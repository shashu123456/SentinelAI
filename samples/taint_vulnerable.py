"""Sample: Python code with source -> sink flows that AST taint analysis flags."""

import os
import sqlite3

import requests


def run_command(request):
    command = request.args.get("cmd")
    return os.system(command)


def find_user(request):
    name = request.args.get("name")
    query = f"SELECT * FROM users WHERE name = '{name}'"
    conn = sqlite3.connect("app.db")
    return conn.execute(query)


def fetch_remote(request):
    url = request.args.get("url")
    return requests.get(url)


def read_file(request):
    path = request.args.get("path")
    with open(path) as handle:
        return handle.read()


def run_expression(request):
    expression = request.args.get("expr")
    return eval(expression)
