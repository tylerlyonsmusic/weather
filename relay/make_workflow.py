#!/usr/bin/env python3
"""Writes .github/workflows/weather-relay.yml: one run = N refreshes about 10 minutes apart (~5 hours).
The hourly schedule queues the next run behind the current one; a push replaces it. Run: python relay/make_workflow.py"""
import os
N = 30
HERE = os.path.dirname(os.path.abspath(__file__))
head = open(os.path.join(HERE, "..", ".github", "workflows", "weather-relay.yml")).read().split("jobs:\n")[0] + "jobs:\n"
job = open(os.path.join(HERE, "job-template.yml")).read()
out = head
for i in range(1, N + 1):
    needs = "" if i == 1 else "    needs: refresh-%02d\n    if: ${{ !cancelled() }}\n" % (i - 1)
    wait = "" if i == 1 else "      - name: Wait about 8 minutes\n        run: sleep 470\n"
    out += job % {"i": i, "needs": needs, "wait": wait}
open(os.path.join(HERE, "..", ".github", "workflows", "weather-relay.yml"), "w").write(out)
print("wrote", N, "refresh jobs")
