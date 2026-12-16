#!/usr/bin/env bash
cd "$(dirname "$0")"
python3 agent.py < queries.txt
