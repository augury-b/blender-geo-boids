#!/usr/bin/env python3
"""Reusable, idempotent Google Drive project & research scaffolder and sync CLI.

Wraps the official `gdrive` CLI cleanly so every project under `02-projects/<slug>/`
and every research track under `03-research/<topic>/` shares an identical,
reproducible, mobile-auditable Drive layout.
"""

import argparse
import glob
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional


DEFAULT_DRIVE_ROOT_ID = os.environ.get(
    "ANTIGRAVITY_DRIVE_ROOT_ID", "1ighN6TS7mdhNVru_LNDP5F1SYB4yVd2z"
)
FOLDER_MIME = "application/vnd.google-apps.folder"

CATEGORY_FOLDERS = {
    "project": "02-projects",
    "research": "03-research",
}

STANDARD_SUBFOLDERS = {
    "project": [
        "outputs",
        "outputs/contact-sheets",
        "outputs/raw-frames",
        "outputs/reports",
        "blends",
        "docs",
        "assets",
    ],
    "research": [
        "notes",
        "sources",
        "outputs",
    ],
}


def folder_url(folder_id: str) -> str:
    return f"https://drive.google.com/drive/folders/{folder_id}"


def file_url(file_id: str) -> str:
    return f"https://drive.google.com/file/d/{file_id}/view"


class DriveSyncClient:
    """Thin idempotent wrapper over `gdrive` readonly/mutate commands."""

    def __init__(self, dry_run: bool = False):
        self.dry_run = dry_run
        self._ls_cache: Dict[str, List[Dict[str, Any]]] = {}

    def _run(self, args: List[str]) -> str:
        cmd = ["gdrive"] + args
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(
                f"Command failed ({proc.returncode}): {' '.join(cmd)}\n"
                f"stdout: {proc.stdout}\nstderr: {proc.stderr}"
            )
        return proc.stdout.strip()

    def list_folder(self, folder_id: str, force: bool = False) -> List[Dict[str, Any]]:
        if folder_id.startswith("DRYRUN_"):
            return []
        if not force and folder_id in self._ls_cache:
            return self._ls_cache[folder_id]
        raw = self._run(["readonly", "ls", folder_id, "--json"])
        items = json.loads(raw) if raw else []
        self._ls_cache[folder_id] = items
        return items

    def ensure_folder(self, name: str, parent_id: str) -> str:
        for item in self.list_folder(parent_id):
            if item.get("mimeType") == FOLDER_MIME and item.get("name") == name:
                return item["id"]

        if self.dry_run:
            fake_id = f"DRYRUN_{name}"
            print(f"[DRY-RUN] mkdir '{name}' under {parent_id}")
            return fake_id

        out = self._run(["mutate", "mkdir", name, "--parent", parent_id, "--json"])
        folder_id: Optional[str] = None
        if out.startswith("{"):
            try:
                folder_id = json.loads(out).get("id")
            except json.JSONDecodeError:
                folder_id = None
        if not folder_id:
            m = re.search(r"\(ID:\s*([A-Za-z0-9_-]+)\)", out)
            if m:
                folder_id = m.group(1)
        if not folder_id:
            # Refresh parent listing and match exact folder name as final safeguard
            for item in self.list_folder(parent_id, force=True):
                if item.get("mimeType") == FOLDER_MIME and item.get("name") == name:
                    folder_id = item["id"]
                    break
        if not folder_id:
            raise RuntimeError(f"Could not parse folder ID from gdrive mkdir output: {out!r}")

        self._ls_cache.pop(parent_id, None)
        return folder_id

    def ensure_folder_path(self, rel_path: str, base_folder_id: str) -> str:
        clean = rel_path.strip("/")
        if not clean or clean == ".":
            return base_folder_id
        curr = base_folder_id
        for part in clean.split("/"):
            curr = self.ensure_folder(part, curr)
        return curr

    def sync_file(self, local_path: Path, parent_id: str) -> Dict[str, str]:
        if not local_path.is_file():
            raise FileNotFoundError(f"Local file does not exist: {local_path}")

        existing_id: Optional[str] = None
        for item in self.list_folder(parent_id):
            if item.get("mimeType") != FOLDER_MIME and item.get("name") == local_path.name:
                existing_id = item["id"]
                break

        if self.dry_run:
            action = "update" if existing_id else "upload"
            fid = existing_id or f"DRYRUN_{local_path.name}"
            print(f"[DRY-RUN] {action} {local_path} -> {parent_id}")
            return {
                "id": fid,
                "name": local_path.name,
                "action": f"dry-run-{action}",
                "url": file_url(fid),
                "local_path": str(local_path.resolve()),
            }

        if existing_id:
            self._run(["mutate", "update", existing_id, str(local_path)])
            fid = existing_id
            action = "updated"
        else:
            out = self._run(["mutate", "upload", str(local_path), "--parent", parent_id, "--json"])
            fid = ""
            if out.startswith("{"):
                try:
                    fid = json.loads(out).get("id", "")
                except json.JSONDecodeError:
                    fid = ""
            if not fid:
                m = re.search(r'"id"\s*:\s*"([A-Za-z0-9_-]+)"', out) or re.search(
                    r"\(ID:\s*([A-Za-z0-9_-]+)\)", out
                )
                if m:
                    fid = m.group(1)
            if not fid:
                raise RuntimeError(f"Could not parse uploaded file ID from: {out!r}")
            self._ls_cache.pop(parent_id, None)
            action = "uploaded"

        return {
            "id": fid,
            "name": local_path.name,
            "action": action,
            "url": file_url(fid),
            "local_path": str(local_path.resolve()),
        }


def resolve_local_sources(spec: str) -> List[Path]:
    p = Path(spec)
    if p.is_file():
        return [p]
    if p.is_dir():
        return sorted(
            [c for c in p.iterdir() if c.is_file() and not c.name.startswith(".")],
            key=lambda x: x.name,
        )
    matches = sorted(
        [Path(m) for m in glob.glob(spec, recursive=True) if Path(m).is_file()],
        key=lambda x: x.name,
    )
    if not matches:
        raise FileNotFoundError(f"No local files matched source pattern: {spec}")
    return matches


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="Scaffold & sync modular Projects (02-projects/) or Research (03-research/) to Antigravity Drive Cloud."
    )
    ap.add_argument(
        "--kind",
        required=True,
        choices=sorted(CATEGORY_FOLDERS.keys()),
        help="Target workspace pillar: 'project' (02-projects/) or 'research' (03-research/).",
    )
    ap.add_argument(
        "--slug",
        required=True,
        help="Clean lowercase folder slug (e.g. 'boid-research', '_PROJECT_TEMPLATE').",
    )
    ap.add_argument(
        "--root-id",
        default=DEFAULT_DRIVE_ROOT_ID,
        help="Antigravity Drive Cloud root folder ID.",
    )
    ap.add_argument(
        "--sync-map",
        action="append",
        default=[],
        metavar="SUBFOLDER=LOCAL_PATH_OR_GLOB",
        help="Repeatable mapping of Drive subfolder to local file, directory, or glob (use '.' for slug root).",
    )
    ap.add_argument(
        "--manifest-out",
        type=Path,
        default=None,
        help="Optional output path to save a JSON manifest of folder and file IDs + URLs.",
    )
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="Print planned Drive operations without mutating Drive.",
    )
    return ap.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    client = DriveSyncClient(dry_run=args.dry_run)

    category_name = CATEGORY_FOLDERS[args.kind]
    category_id = client.ensure_folder(category_name, args.root_id)
    target_id = client.ensure_folder(args.slug, category_id)

    folders: Dict[str, Dict[str, str]] = {
        ".": {"id": target_id, "url": folder_url(target_id)},
    }
    for sub in STANDARD_SUBFOLDERS[args.kind]:
        fid = client.ensure_folder_path(sub, target_id)
        folders[sub] = {"id": fid, "url": folder_url(fid)}

    synced_files: Dict[str, Dict[str, str]] = {}
    for entry in args.sync_map:
        if "=" not in entry:
            raise ValueError(f"Invalid --sync-map '{entry}'; expected SUBFOLDER=LOCAL_PATH_OR_GLOB")
        sub, src_spec = entry.split("=", 1)
        clean_sub = sub.strip().strip("/") or "."
        dest_folder_id = folders[clean_sub]["id"] if clean_sub in folders else client.ensure_folder_path(clean_sub, target_id)
        if clean_sub not in folders:
            folders[clean_sub] = {"id": dest_folder_id, "url": folder_url(dest_folder_id)}

        for lp in resolve_local_sources(src_spec.strip()):
            res = client.sync_file(lp, dest_folder_id)
            rel_file = res["name"] if clean_sub == "." else f"{clean_sub}/{res['name']}"
            synced_files[rel_file] = res
            print(f"[{res['action'].upper()}] {rel_file} -> {res['id']} ({res['url']})")

    manifest = {
        "kind": args.kind,
        "slug": args.slug,
        "root_id": args.root_id,
        "category": {"name": category_name, "id": category_id, "url": folder_url(category_id)},
        "target": {"name": args.slug, "id": target_id, "url": folder_url(target_id)},
        "folders": folders,
        "files": synced_files,
    }

    if args.manifest_out:
        args.manifest_out.parent.mkdir(parents=True, exist_ok=True)
        args.manifest_out.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(f"Wrote manifest to {args.manifest_out}")
    else:
        print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
