"""Run Paala Pehredaar's AWS stack on this laptop, with no AWS account (see docs/LOCAL_AWS.md).

  python tools/local_aws.py up        start the emulators (Docker) and create table, bucket, state machine
  python tools/local_aws.py lambda    build and serve the real Lambda functions (sam local start-lambda, port 3001)
  python tools/local_aws.py api [port] run the app's API (default port 8787) against DynamoDB Local, S3 and SNS
  python tools/local_aws.py nightly   start the 6 PM Step Functions run now and print what each step did
  python tools/local_aws.py nightly 2023-01-15   the same run on the 15 Jan 2023 cold wave (sends SMS)
  python tools/local_aws.py show      what is in DynamoDB, S3 and SNS now
  python tools/local_aws.py ai [crop ...]  start Ollama with a small open model and ask the Strands agent (optional)
  python tools/local_aws.py down      stop the emulators (data in DynamoDB Local is kept)

Same code and the same infra/template.yaml as the real deployment: only the endpoints differ.
Emulators: DynamoDB Local and Step Functions Local (published by AWS), moto (S3, SNS), SAM CLI (Lambda).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INFRA = ROOT / "infra"
COMPOSE = INFRA / "local" / "docker-compose.yml"
LOCAL_TEMPLATE = INFRA / ".template-local.yaml"  # generated, gitignored; next to template.yaml so CodeUri paths hold

REGION = "ap-south-1"
ACCOUNT = "123456789012"  # the fixed account id the emulators use
TABLE = "paala-local"
BUCKET = "paala-local-photos"
MACHINE = "NightlyPipeline"
PORTS = {"dynamodb": 8000, "moto": 5000, "stepfunctions": 8084, "lambda": 3001, "ollama": 11434}
AI_MODEL = "qwen2.5:1.5b"  # ~1 GB, Apache-2.0

# Emulators accept any credentials; these are placeholders, not keys.
BASE_ENV = {"AWS_ACCESS_KEY_ID": "local", "AWS_SECRET_ACCESS_KEY": "local", "AWS_REGION": REGION,
            "AWS_DEFAULT_REGION": REGION}


def endpoints(host: str) -> dict:
    return {
        "AWS_ENDPOINT_URL_DYNAMODB": f"http://{host}:{PORTS['dynamodb']}",
        "AWS_ENDPOINT_URL_S3": f"http://{host}:{PORTS['moto']}",
        "AWS_ENDPOINT_URL_SNS": f"http://{host}:{PORTS['moto']}",
    }


def app_env(host: str = "localhost") -> dict:
    env = {**BASE_ENV, **endpoints(host), "TABLE_NAME": TABLE, "BUCKET_NAME": BUCKET, "NOTIFY_CHANNELS": "sms"}
    if _answers(PORTS["ollama"]):  # `ai` was run: unknown crops go to the Strands agent on the local model
        env |= {"OLLAMA_HOST": f"http://{host}:{PORTS['ollama']}", "OLLAMA_MODEL": AI_MODEL}
    return env


def _answers(port: int) -> bool:
    try:
        urllib.request.urlopen(f"http://localhost:{port}", timeout=1)
        return True
    except urllib.error.HTTPError:
        return True
    except Exception:  # noqa: BLE001
        return False


def client(service: str):
    import boto3

    url = {"dynamodb": PORTS["dynamodb"], "s3": PORTS["moto"], "sns": PORTS["moto"],
           "stepfunctions": PORTS["stepfunctions"]}[service]
    return boto3.client(service, endpoint_url=f"http://localhost:{url}", region_name=REGION,
                        aws_access_key_id="local", aws_secret_access_key="local")


# ------------------------------------------------------------------ template

class _Tolerant(__import__("yaml").SafeLoader):
    """Reads CloudFormation YAML, keeping !Ref / !GetAtt / !Sub as plain values."""


def _tag(loader, suffix, node):
    import yaml

    if isinstance(node, yaml.ScalarNode):
        return {suffix: loader.construct_scalar(node)}
    if isinstance(node, yaml.SequenceNode):
        return {suffix: loader.construct_sequence(node)}
    return {suffix: loader.construct_mapping(node)}


_Tolerant.add_multi_constructor("!", _tag)


def template() -> dict:
    import yaml

    return yaml.load((INFRA / "template.yaml").read_text(encoding="utf-8"), Loader=_Tolerant)


def _older_map_syntax(node):
    """Step Functions Local predates `ItemProcessor` (2022); an inline Map means the same with `Iterator`."""
    if isinstance(node, dict):
        node = {k: _older_map_syntax(v) for k, v in node.items()}
        if node.get("Type") == "Map" and "ItemProcessor" in node:
            proc = dict(node.pop("ItemProcessor"))
            proc.pop("ProcessorConfig", None)
            node["Iterator"] = proc
        return node
    if isinstance(node, list):
        return [_older_map_syntax(v) for v in node]
    return node


def state_machine_definition() -> str:
    """The nightly pipeline exactly as in template.yaml, with the Lambda ARNs filled in."""
    props = template()["Resources"][MACHINE]["Properties"]
    text = json.dumps(_older_map_syntax(props["Definition"]))
    for name, value in props["DefinitionSubstitutions"].items():
        logical = value["GetAtt"].split(".")[0]
        text = text.replace("${" + name + "}", f"arn:aws:lambda:{REGION}:{ACCOUNT}:function:{logical}")
    return text


def write_local_template() -> None:
    """template.yaml for `sam local`: x86_64 (the laptop's CPU) and the emulator endpoints as environment."""
    text = (INFRA / "template.yaml").read_text(encoding="utf-8")
    text = text.replace("Architectures: [arm64]", "Architectures: [x86_64]")
    text = text.replace("TABLE_NAME: !Ref PaalaTable", f"TABLE_NAME: {TABLE}")
    text = text.replace("BUCKET_NAME: !Ref PhotoBucket", f"BUCKET_NAME: {BUCKET}")
    text = text.replace("NOTIFY_CHANNELS: !Ref NotifyChannels", "NOTIFY_CHANNELS: sms")
    extra = "".join(f"\n        {k}: {v}" for k, v in endpoints("host.docker.internal").items())
    text, n = re.subn(r"(\n      Variables:)", r"\1" + extra.replace("\\", "\\\\"), text, count=1)
    assert n == 1, "Globals environment not found in template.yaml"
    LOCAL_TEMPLATE.write_text("# GENERATED by tools/local_aws.py from template.yaml - do not edit\n" + text, encoding="utf-8")


# ------------------------------------------------------------------ commands

def wait_for(port: int, seconds: int = 60) -> None:
    for _ in range(seconds):
        try:
            urllib.request.urlopen(f"http://localhost:{port}", timeout=2)
            return
        except urllib.error.HTTPError:
            return  # it answered
        except Exception:  # noqa: BLE001
            time.sleep(1)
    raise SystemExit(f"nothing answering on port {port}")


def up() -> None:
    subprocess.run(["docker", "compose", "-f", str(COMPOSE), "up", "-d"], check=True)
    for name in ("dynamodb", "moto", "stepfunctions"):
        wait_for(PORTS[name])

    tdef = template()["Resources"]["PaalaTable"]["Properties"]
    ddb = client("dynamodb")
    if TABLE not in ddb.list_tables()["TableNames"]:
        ddb.create_table(TableName=TABLE, BillingMode=tdef["BillingMode"],
                         AttributeDefinitions=tdef["AttributeDefinitions"], KeySchema=tdef["KeySchema"])
    print(f"DynamoDB   table {TABLE}  (keys from template.yaml)")

    s3 = client("s3")
    if BUCKET not in [b["Name"] for b in s3.list_buckets()["Buckets"]]:
        s3.create_bucket(Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": REGION})
    print(f"S3         bucket {BUCKET}")

    sfn = client("stepfunctions")
    arn = f"arn:aws:states:{REGION}:{ACCOUNT}:stateMachine:{MACHINE}"
    role = f"arn:aws:iam::{ACCOUNT}:role/{MACHINE}Role"
    if any(m["stateMachineArn"] == arn for m in sfn.list_state_machines()["stateMachines"]):
        sfn.update_state_machine(stateMachineArn=arn, definition=state_machine_definition())
    else:
        sfn.create_state_machine(name=MACHINE, definition=state_machine_definition(), roleArn=role, type="STANDARD")
    print(f"Step Functions  {MACHINE}  (definition from template.yaml)")
    write_local_template()
    print("\nNext, in two more terminals:\n  python tools/local_aws.py lambda\n  python tools/local_aws.py api")


def sam_lambda() -> None:
    write_local_template()
    env = {**os.environ, **BASE_ENV}
    build = INFRA / ".aws-sam-local"
    subprocess.run(["sam", "build", "--template-file", str(LOCAL_TEMPLATE), "--build-dir", str(build)],
                   check=True, env=env, cwd=INFRA, shell=os.name == "nt")
    subprocess.run(["sam", "local", "start-lambda", "--template-file", str(build / "template.yaml"),
                    "--port", str(PORTS["lambda"]), "--region", REGION, "--warm-containers", "LAZY"],
                   env=env, cwd=INFRA, shell=os.name == "nt")


def api(port: str = "8787") -> None:
    env = {**os.environ, **app_env()}
    print(f"API on port {port}: DynamoDB Local, S3 and SNS (moto) instead of the local JSON file")
    subprocess.run([sys.executable, "local_server.py", port], env=env, cwd=ROOT / "backend")


def nightly(replay: str = "") -> None:
    """`nightly` = tonight's real forecast; `nightly 2023-01-15` = replay that cold wave (village correction 1.5 °C)."""
    sfn = client("stepfunctions")
    arn = f"arn:aws:states:{REGION}:{ACCOUNT}:stateMachine:{MACHINE}"
    payload = {"night_of": replay, "correction_c": 1.5} if replay else {}
    run = sfn.start_execution(stateMachineArn=arn, name=f"evening-{time.strftime('%Y%m%d-%H%M%S')}",
                              input=json.dumps(payload))
    print(f"Started {MACHINE} run {run['executionArn'].rsplit(':', 1)[-1]}  (EventBridge does this at 6 PM IST on AWS)")
    while True:
        d = sfn.describe_execution(executionArn=run["executionArn"])
        if d["status"] != "RUNNING":
            break
        time.sleep(2)
    for e in sfn.get_execution_history(executionArn=run["executionArn"])["events"]:
        kind = e["type"]
        if kind in ("TaskStateEntered", "MapStateEntered", "MapIterationStarted", "TaskSucceeded", "TaskFailed"):
            info = e.get("stateEnteredEventDetails", {}).get("name") or ""
            print(f"  {e['timestamp']:%H:%M:%S}  {kind:<20} {info}")
    print(f"Status: {d['status']}")
    if d.get("output"):
        out = json.loads(d["output"])
        for g in out if isinstance(out, list) else [out]:
            print("  ", json.dumps(g, ensure_ascii=False)[:300])


def show() -> None:
    from collections import Counter

    items = client("dynamodb").scan(TableName=TABLE)["Items"]
    kinds = Counter(i.get("kind", {}).get("S", i["sk"]["S"].split("#")[0]) for i in items)
    print(f"DynamoDB {TABLE}: {len(items)} items  " + ", ".join(f"{k} {n}" for k, n in kinds.most_common()))
    objs = client("s3").list_objects_v2(Bucket=BUCKET).get("Contents", [])
    print(f"S3 {BUCKET}: {len(objs)} objects")
    for o in objs[:10]:
        print(f"   {o['Key']}  {o['Size']} bytes")
    try:
        sent = json.load(urllib.request.urlopen(
            f"http://localhost:{PORTS['moto']}/moto-api/data.json"))["sns"].get("SMS", [])
    except Exception:  # noqa: BLE001
        sent = []
    print(f"SNS: {len(sent)} SMS published")
    for m in sent[-5:]:
        to = str(m.get("phone_number") or m.get("PhoneNumber") or "")
        print(f"   to {to[:3]}*****{to[-4:]}: {m.get('message', '')[:70]}...")


def ai(*crops: str) -> None:
    subprocess.run(["docker", "compose", "-f", str(COMPOSE), "--profile", "ai", "up", "-d", "ollama"], check=True)
    wait_for(PORTS["ollama"])
    subprocess.run(["docker", "compose", "-f", str(COMPOSE), "exec", "ollama", "ollama", "pull", AI_MODEL], check=True)
    os.environ |= {"OLLAMA_HOST": f"http://localhost:{PORTS['ollama']}", "OLLAMA_MODEL": AI_MODEL}
    sys.path.insert(0, str(ROOT / "backend"))
    from paala import agent

    for crop in crops or ("kalonji (nigella)", "papaya", "oats"):
        print(f"Strands agent ({AI_MODEL}): {crop} -> {agent.classify_crop_sensitivity(crop)}")
    print("Restart `api` so it uses the agent for crops that are not in the table.")


def down() -> None:
    subprocess.run(["docker", "compose", "-f", str(COMPOSE), "--profile", "ai", "down"], check=True)


if __name__ == "__main__":
    cmds = {"up": up, "lambda": sam_lambda, "api": api, "nightly": nightly, "show": show, "ai": ai, "down": down}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds:
        raise SystemExit(__doc__)
    cmds[sys.argv[1]](*sys.argv[2:])
