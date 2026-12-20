"""Ephemeral, loopback-only services. No host port, caller endpoint or runtime download."""
from base64 import b64encode
from contextlib import ExitStack, contextmanager
from hashlib import sha256
import json
import os
import re
import secrets
import subprocess
import sys
import time

IMAGES = {
    "client": "python@sha256:3ed2b2d6f92e4b4fce1ae0ea0e6759f05799626387ec288962e947565ab7d3dc",
    "postgres": "postgres@sha256:e7642ac3e515e24afb33f63eb6a21f3326e4c0ae6110129f5ef206ee48502c93",
    "ehrbase": "ehrbase/ehrbase@sha256:d2c1452b3456a3f3c8bb99db5b6b2c203388246a9b6667376033b9ed365ca732",
    "blaze": "samply/blaze@sha256:a63809007496d26664e875e20baa1cc2f438b1370feb66542e732babc92c747a",
}
SQL = "5efb2e4d8ff7e14e416013e391c2168d9092458b14a70364b9b9a602830a7a15"
BASE = "/ehrbase/rest/openehr/v1"
FORMS = "/definition/template/adl1.4"
# Run in the client container. Only a fixed script is passed on argv. No URL handling,
# proxy discovery, redirects, repeated writes or unbounded reads.
CLIENT = """
from http.client import HTTPConnection
import json, sys
port, method, path, headers = json.loads(sys.stdin.buffer.readline(4096))
body = sys.stdin.buffer.read(262145)
if port not in (8080, 8180) or len(body)>262144 or method not in ('GET','POST','PUT'):
    sys.exit(1)
conn = HTTPConnection('127.0.0.1', port, timeout=20)
try:
    conn.request(method, path, body or None, headers)
    reply = conn.getresponse()
    data = reply.read(2097153)
    if len(data)>2097152:
        sys.exit(1)
    selected = {}
    for key in ('Location','ETag','Content-Type'):
        values = reply.headers.get_all(key, [])
        if len(values)>1:
            sys.exit(1)
        if values:
            selected[key]=values[0]
    print(json.dumps([reply.status,selected]),flush=True)
    sys.stdout.buffer.write(data)
except ConnectionRefusedError:
    print('[0,{}]')
finally:
    conn.close()
"""


def check(ok, message):
    if not ok:
        raise ValueError(message)


def docker(*args, data=b"", env=None, timeout=40):
    settings = {k: v for k, v in os.environ.items() if not k.startswith("DOCKER_") or k == "DOCKER_CONFIG"}
    if env:
        settings.update(env)
    result = subprocess.run(["docker", "--host=unix:///var/run/docker.sock", *args], input=data,
                            capture_output=True, env=settings, timeout=timeout, check=True)
    return result.stdout


def start(stack, role, network, options, env, *cmd):
    args = ["create", "--label", "org.openehr.bridge.synthetic-pilot=true", "--pull", "never",
            "--network", network, "--platform", "linux/amd64", "--read-only", "--pids-limit", "256",
            "--log-driver", "none", "--security-opt", "no-new-privileges"]
    if role != "postgres":
        args.extend(["--cap-drop", "ALL"])
    for key in env:
        args.extend(["-e", key])
    cid = docker(*args, *options, IMAGES[role], *cmd, env=env, timeout=90).decode().strip()
    check(re.fullmatch("[0-9a-f]{64}", cid), "Container identity")
    stack.callback(docker, "rm", "-fv", cid)
    docker("start", cid)
    return cid


class Services:
    def __init__(self, client, password, app):
        self.client = client
        self.app = app
        self.auth = "Basic " + b64encode(("pilot:" + password).encode()).decode()

    def restart(self):
        docker("restart", "-t", "10", self.app)
        self.wait(BASE + FORMS, 401)

    def request(self, path, method="GET", body=b"", *, xml=False, auth=True, condition=None):
        ehr = path.startswith(BASE + "/")
        check(ehr or path.startswith("/fhir/"), "Route")
        mime = ("application/xml" if xml else "application/json") if ehr else "application/fhir+json"
        headers = {"Accept": mime}
        if ehr and auth:
            headers["Authorization"] = self.auth
        if method != "GET":
            headers["Prefer"] = "return=representation"
        if body:
            headers["Content-Type"] = mime
        if condition:
            headers.update(condition)
        packet = json.dumps([8180 if ehr else 8080, method, path, headers]).encode() + b"\n" + body
        response = docker("exec", "-i", self.client, "python", "-IBc", CLIENT, data=packet)
        frame, raw = response.split(b"\n", 1)
        status, headers = json.loads(frame)
        return status, headers, raw

    def wait(self, path, status):
        for _ in range(90):
            actual, _, data = self.request(path, auth=False)
            if actual == status:
                return data
            check(actual in (0, 503), "Unexpected readiness response")
            time.sleep(1)
        raise TimeoutError("Service readiness")


def init_sql(cache, admin, restricted):
    script = cache / "pilot-createdb.sql"
    check(script.resolve() == script and script.is_file() and script.stat().st_size < 16384, "SQL path")
    raw = script.read_bytes()
    check(sha256(raw).hexdigest() == SQL, "Database setup digest")
    for role, secret in (("ehrbase", admin), ("ehrbase_restricted", restricted)):
        prefix = f"CREATE ROLE {role} WITH LOGIN PASSWORD ".encode()
        raw, count = re.subn(prefix + rb"'[^']+';", prefix + b"'" + secret.encode() + b"';", raw)
        check(count == 1, "Database credential substitution")
    return raw


@contextmanager
def sandbox(cache):
    admin, reader, password = [secrets.token_hex(24) for _ in range(3)]
    sql = init_sql(cache, admin, reader)
    with ExitStack() as stack:
        client = start(stack, "client", "none", ["--user", "65534", "--memory", "96m"], {}, "sleep", "1200")
        docker("exec", client, "python", "-IBc",
               "import socket, sys; sys.exit([n for i,n in socket.if_nameindex()] != ['lo'])")
        network = "container:" + client
        db = start(stack, "postgres", network,
                   ["--memory", "640m", "--tmpfs", "/var/lib/postgresql/data:rw,size=384m",
                    "--tmpfs", "/var/run/postgresql:rw,size=16m", "--tmpfs", "/tmp:rw,size=32m"],
                   {"POSTGRES_PASSWORD": secrets.token_hex(24), "POSTGRES_INITDB_ARGS": "--auth-host=scram-sha-256"})
        # Blaze loads RocksDB JNI in /tmp even with the in-memory configuration.
        start(stack, "blaze", network,
              ["--memory", "1536m", "--tmpfs", "/tmp:rw,exec,nosuid,nodev,size=128m,mode=1777"],
              {"BASE_URL": "http://127.0.0.1:8080", "STORAGE": "in-memory",
               "JAVA_TOOL_OPTIONS": "-Xms128m -Xmx768m -XX:ActiveProcessorCount=2"})
        for _ in range(45):
            try:
                docker("exec", db, "pg_isready", "-h", "127.0.0.1", "-U", "postgres")
                break
            except subprocess.CalledProcessError:
                time.sleep(1)
        else:
            raise TimeoutError("Database readiness")
        docker("exec", "-i", db, "psql", "-X", "-U", "postgres", "-v", "ON_ERROR_STOP=1", data=sql)
        app = start(
              stack, "ehrbase", network,
              ["--memory", "1536m", "--tmpfs", "/tmp:rw,nosuid,nodev,size=160m,mode=1777"],
              {"SERVER_PORT": "8180", "SERVER_NODENAME": "pilot.ehr.invalid",
               "DB_URL": "jdbc:postgresql://127.0.0.1:5432/ehrbase",
               "DB_USER_ADMIN": "ehrbase", "DB_PASS_ADMIN": admin, "DB_USER": "ehrbase_restricted",
               "DB_PASS": reader, "SECURITY_AUTHTYPE": "BASIC", "SECURITY_AUTHUSER": "pilot",
               "SECURITY_AUTHPASSWORD": password, "SECURITY_AUTHADMINUSER": "pilot-admin",
               "SECURITY_AUTHADMINPASSWORD": secrets.token_hex(24), "VALIDATION_EXTERNALTERMINOLOGY_ENABLED": "false",
               "JAVA_OPTS": "-Xmx768m -XX:ActiveProcessorCount=2 -Djava.io.tmpdir=/tmp"})
        services = Services(client, password, app)
        metadata = json.loads(services.wait("/fhir/metadata", 200))
        check(metadata["resourceType"] == "CapabilityStatement" and metadata["fhirVersion"] == "4.0.1"
              and metadata["software"]["name"] == "Blaze" and metadata["software"]["version"] == "1.14.0",
              "FHIR server")
        services.wait(BASE + FORMS, 401)
        yield services


if __name__ == "__main__":
    # Acquisition is separate from the runtime path.
    if sys.argv[1:] != ["--pull"]:
        sys.exit("Expected --pull to acquire the four pinned Linux amd64 images.")
    for image in IMAGES.values():
        docker("pull", "--platform", "linux/amd64", image, timeout=600)
        print("Acquired", image)
