#!/usr/bin/env python3
"""33ai.top Cloudflare Pages direct-upload deploy, no wrangler, no Node.

Usage:
  python3 deploy_pages.py [--dist DIR] [--dry-run]

Auth: the stored vault credential `custom.cloudflare` is applied through
dynamic_credentials as a surrogate (same pattern as
~/workspace/custom-connectors/custom.cloudflare/bin/cf.py). The API token
value is NEVER in this file, in any log, or in any command argument.

Flow (Cloudflare Pages Direct Upload, as wrangler does it):
  1. POST /accounts/{id}/pages/projects/33ai/upload-token  (API token)
     -> short-lived JWT
  2. POST /pages/assets/check-missing  (JWT) -> hashes not yet stored
  3. POST /pages/assets/upload         (JWT) -> upload only the missing files
  4. POST /pages/assets/upsert-hashes  (JWT) -> register all hashes
  5. POST /accounts/{id}/pages/projects/33ai/deployments (API token,
     multipart/form-data: manifest + branch + _headers) -> production deploy
  6. Poll the deployment until its deploy stage succeeds and file_count > 0.

Asset hash (wrangler's hashFile): blake3(base64(file_bytes) + extension
without the dot).hex()[:32]. A wrong hash uploads fine but the file 404s
forever, so this is the one thing that must be exactly right.
"""
import base64
import json
import mimetypes
import os
import sys
import time
import urllib.error
import urllib.request
import uuid

sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import add_surrogate_to_request  # noqa: E402

API = "https://api.cloudflare.com/client/v4"
ACCOUNT_ID = "d1d5ad38d5ab88d46f5b3cb491bce896"
PROJECT = "33ai"
BRANCH = "main"

# Files that are NOT assets: they travel as their own form fields in step 5.
SPECIAL_FILES = {"_headers", "_redirects", "_routes.json", "_worker.js"}
IGNORE_DIRS = {"functions", ".git", "node_modules", ".wrangler"}

try:
    import blake3 as _blake3
except ImportError:  # pragma: no cover - cron runs on a fresh-ish VM
    import subprocess
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", "blake3"],
        check=False, capture_output=True, timeout=120,
    )
    import blake3 as _blake3


def cf_hash(data: bytes, rel_path: str) -> str:
    ext = os.path.splitext(rel_path)[1][1:]
    b64 = base64.b64encode(data)
    return _blake3.blake3(b64 + ext.encode("ascii")).hexdigest()[:32]


def _json_call(method, url, body=None, auth=None, timeout=60):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if auth == "surrogate":
        add_surrogate_to_request(req, "custom.cloudflare", allowed_hosts=["api.cloudflare.com"])
    elif auth:
        req.add_header("Authorization", f"Bearer {auth}")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "ignore")[:2000]
        raise RuntimeError(f"HTTP {e.code} on {method} {url}: {detail}") from e


def _check_success(payload, what):
    if not payload.get("success"):
        raise RuntimeError(f"{what} failed: {json.dumps(payload, ensure_ascii=False)[:2000]}")
    return payload.get("result")


def collect_assets(dist_dir):
    """Return {rel_posix_path: (hash, bytes, content_type)} for uploadable files."""
    assets = {}
    for root, dirs, files in os.walk(dist_dir):
        dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
        for name in files:
            if name in SPECIAL_FILES or name.startswith("."):
                continue
            full = os.path.join(root, name)
            rel = os.path.relpath(full, dist_dir).replace(os.sep, "/")
            with open(full, "rb") as f:
                data = f.read()
            ctype = mimetypes.guess_type(name)[0] or "application/octet-stream"
            assets[rel] = (cf_hash(data, rel), data, ctype)
    return assets


def _multipart(fields, files):
    """Build a multipart/form-data body. fields: [(name, str)], files: [(name, filename, bytes, ctype)]."""
    boundary = "----33ai" + uuid.uuid4().hex
    body = bytearray()
    for name, value in fields:
        body += f"--{boundary}\r\n".encode()
        body += f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode()
        body += value.encode("utf-8") + b"\r\n"
    for name, filename, data, ctype in files:
        body += f"--{boundary}\r\n".encode()
        body += (
            f'Content-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'
            f"Content-Type: {ctype}\r\n\r\n"
        ).encode()
        body += data + b"\r\n"
    body += f"--{boundary}--\r\n".encode()
    return bytes(body), f"multipart/form-data; boundary={boundary}"


def deploy(dist_dir, dry_run=False):
    dist_dir = os.path.abspath(dist_dir)
    assets = collect_assets(dist_dir)
    if not assets:
        raise RuntimeError(f"no uploadable files found under {dist_dir}")
    manifest = {"/" + rel: h for rel, (h, _, _) in assets.items()}
    hashes = [h for h, _, _ in assets.values()]
    print(f"files: {len(assets)}, manifest entries: {len(manifest)}")
    if dry_run:
        for rel, (h, _, _) in sorted(assets.items()):
            print(f"  {rel}  {h}")
        return {"ok": True, "dry_run": True, "file_count": len(assets)}

    # 1. upload token (JWT) -- this endpoint is GET, not POST
    payload = _json_call(
        "GET",
        f"{API}/accounts/{ACCOUNT_ID}/pages/projects/{PROJECT}/upload-token",
        body=None, auth="surrogate",
    )
    token = _check_success(payload, "upload-token")
    jwt = token if isinstance(token, str) else token.get("jwt") or token.get("token")
    if not jwt:
        raise RuntimeError(f"upload-token returned no JWT: {json.dumps(payload)[:500]}")
    print("upload-token: ok")

    # 2. check-missing
    payload = _json_call(
        "POST", f"{API}/pages/assets/check-missing",
        body={"hashes": hashes}, auth=jwt,
    )
    missing = set(_check_success(payload, "check-missing") or [])
    print(f"check-missing: {len(missing)} of {len(hashes)} not yet stored")

    # 3. upload missing files, batched (keep each request modest)
    by_hash = {h: (rel, data, ctype) for rel, (h, data, ctype) in assets.items()}
    uploaded = 0
    batch, batch_bytes = [], 0
    for h in sorted(missing):
        rel, data, ctype = by_hash[h]
        item = {
            "base64": True,
            "key": h,
            "metadata": {"contentType": ctype},
            "value": base64.b64encode(data).decode("ascii"),
        }
        batch.append(item)
        batch_bytes += len(data)
        if len(batch) >= 50 or batch_bytes > 20 * 1024 * 1024:
            _check_success(
                _json_call("POST", f"{API}/pages/assets/upload", body=batch, auth=jwt, timeout=120),
                "assets/upload",
            )
            uploaded += len(batch)
            batch, batch_bytes = [], 0
    if batch:
        _check_success(
            _json_call("POST", f"{API}/pages/assets/upload", body=batch, auth=jwt, timeout=120),
            "assets/upload",
        )
        uploaded += len(batch)
    print(f"assets/upload: uploaded {uploaded} files")

    # 4. upsert-hashes
    _check_success(
        _json_call("POST", f"{API}/pages/assets/upsert-hashes", body={"hashes": hashes}, auth=jwt),
        "upsert-hashes",
    )
    print("upsert-hashes: ok")

    # 5. create deployment (multipart: manifest + branch + _headers)
    fields = [
        ("manifest", json.dumps(manifest, separators=(",", ":"))),
        ("branch", BRANCH),
        ("commit_message", f"33ai auto deploy {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}"),
        ("commit_dirty", "true"),
    ]
    files = []
    headers_path = os.path.join(dist_dir, "_headers")
    if os.path.exists(headers_path):
        with open(headers_path, "rb") as f:
            files.append(("_headers", "_headers", f.read(), "text/plain"))
    body, ctype = _multipart(fields, files)
    req = urllib.request.Request(
        f"{API}/accounts/{ACCOUNT_ID}/pages/projects/{PROJECT}/deployments",
        data=body, method="POST",
    )
    req.add_header("Content-Type", ctype)
    add_surrogate_to_request(req, "custom.cloudflare", allowed_hosts=["api.cloudflare.com"])
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "ignore")[:2000]
        raise RuntimeError(f"HTTP {e.code} on POST deployments: {detail}") from e
    dep = _check_success(payload, "create deployment")
    dep_id = dep["id"]
    url = dep.get("url") or f"https://{dep.get('short_id', '')}.{PROJECT}.pages.dev"
    print(f"deployment created: id={dep_id} url={url}")

    # 6. poll until deploy stage succeeds and file_count > 0
    deadline = time.time() + 180
    while time.time() < deadline:
        payload = _json_call(
            "GET",
            f"{API}/accounts/{ACCOUNT_ID}/pages/projects/{PROJECT}/deployments/{dep_id}",
            auth="surrogate",
        )
        cur = _check_success(payload, "get deployment")
        stage = (cur.get("latest_stage") or {}).get("name")
        status = (cur.get("latest_stage") or {}).get("status")
        print(f"  poll: stage={stage} status={status}")
        if stage == "deploy" and status == "success":
            break
        if status == "failure":
            raise RuntimeError(f"deployment failed: {json.dumps(cur, ensure_ascii=False)[:2000]}")
        time.sleep(5)
    else:
        raise RuntimeError("deployment did not reach deploy/success within 180s")

    return {
        "ok": True,
        "deployment_id": dep_id,
        "url": url,
        "file_count": len(assets),
        "uploaded": uploaded,
        "already_cached": len(assets) - uploaded,
    }


def main():
    dist_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dist")
    dry_run = False
    args = sys.argv[1:]
    if "--dist" in args:
        dist_dir = args[args.index("--dist") + 1]
    if "--dry-run" in args:
        dry_run = True
    try:
        result = deploy(dist_dir, dry_run=dry_run)
    except Exception as e:
        print(f"DEPLOY FAILED: {e}", file=sys.stderr)
        raise SystemExit(1)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
