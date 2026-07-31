import json
import re
from fastapi import FastAPI
from pydantic import BaseModel
from typing import List, Dict, Any

app = FastAPI()


class Step(BaseModel):
    step_number: int
    tool: str
    args: Dict[str, Any]
    tokens_used: int


class RunRequest(BaseModel):
    budget_tokens: int
    steps: List[Step]


def canonicalize(obj):
    if isinstance(obj, dict):
        return {
            k: canonicalize(v)
            for k, v in sorted(obj.items())
            if k != "client_ts"
        }

    if isinstance(obj, list):
        return [canonicalize(x) for x in obj]

    if isinstance(obj, str):
        return re.sub(r"\s+", " ", obj).strip()

    return obj


@app.post("/")
@app.post("/run")
def run_guard(req: RunRequest):

    total = sum(s.tokens_used for s in req.steps)

    if total >= req.budget_tokens:
        return {
            "decision": "halt",
            "reason": "Token budget exceeded."
        }

    canon = []

    for s in req.steps:
        canon.append(
            (
                s.tool,
                json.dumps(canonicalize(s.args), sort_keys=True)
            )
        )

    # ---------- 3 identical calls ----------

    if len(canon) >= 3:

        last = canon[-1]

        count = 1

        for i in range(len(canon)-2, -1, -1):

            if canon[i] == last:
                count += 1
            else:
                break

        if count >= 3:
            return {
                "decision": "halt",
                "reason": "Repeated identical tool call."
            }

    # ---------- ABABAB cycle ----------

    if len(canon) >= 6:

        tail = canon[-6:]

        if (
            tail[0] == tail[2] == tail[4]
            and
            tail[1] == tail[3] == tail[5]
            and
            tail[0] != tail[1]
        ):
            return {
                "decision": "halt",
                "reason": "Detected repeating two-step cycle."
            }

    return {
        "decision": "continue",
        "reason": "Run may continue."
    }