import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

import requests

from BFS import append_jsonl, get_all_files, reconnect_session
from config_loader import load_config
from download import download_file, get_download_link


CONFIG: Dict[str, Any] = {}


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def cfg_file(name: str) -> str:
    return CONFIG["files"][name]


def create_session() -> requests.Session:
    headers_config = CONFIG["headers"]
    session = requests.Session()
    session.headers.update({
        "Authorization": headers_config["authorization"],
        "Content-Type": "application/json",
        "Referer": headers_config["referer"],
        "Accept": headers_config["accept"],
        "User-Agent": headers_config["user_agent"],
    })
    return session


def load_progress(filename: str) -> Dict[str, Any]:
    if not os.path.exists(filename):
        return {"completed": {}, "failed": {}}
    try:
        with open(filename, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        return {"completed": {}, "failed": {}}
    data.setdefault("completed", {})
    data.setdefault("failed", {})
    return data


def save_progress(filename: str, progress: Dict[str, Any]) -> None:
    tmp_file = f"{filename}.tmp"
    with open(tmp_file, "w", encoding="utf-8") as f:
        json.dump(progress, f, ensure_ascii=False, indent=2)
    os.replace(tmp_file, filename)


def safe_component(name: str) -> str:
    invalid = '<>:"\\|?*'
    cleaned = "".join("_" if c in invalid else c for c in name).strip()
    return cleaned or "_"


def build_local_path(remote_path: str, fname: str) -> str:
    download_dir = CONFIG["download_dir"]
    if not CONFIG.get("preserve_remote_tree", True):
        return os.path.join(download_dir, safe_component(fname))

    root_path = CONFIG["root_path"]
    relative_path = remote_path
    if root_path and remote_path.startswith(root_path):
        relative_path = remote_path[len(root_path):]
    if not relative_path or relative_path.endswith("/"):
        relative_path = fname

    parts = [safe_component(part) for part in relative_path.split("/") if part]
    if not parts:
        parts = [safe_component(fname)]
    return os.path.join(download_dir, *parts)


def download_with_retry(session: requests.Session, file_info: Dict[str, str], local_path: str) -> bool:
    max_retries = int(CONFIG["max_download_retries"])
    retry_delay = float(CONFIG["retry_delay"])
    timeouts = CONFIG["timeout"]

    for attempt in range(1, max_retries + 1):
        down_link = get_download_link(
            session,
            file_info["path"],
            api_template=CONFIG["api"]["download_link_url"],
            timeout=int(timeouts["download_link"]),
        )
        if down_link and download_file(
            session,
            down_link,
            local_path,
            timeout=int(timeouts["download_file"]),
        ):
            return True

        append_jsonl(cfg_file("error_log"), {
            "time": now(),
            "stage": "download",
            "path": file_info["path"],
            "local_path": local_path,
            "attempt": attempt,
            "error": "download link or file download failed",
        })

        if attempt < max_retries:
            reconnect_session(session)
            wait_seconds = retry_delay * attempt
            print(f"Download failed, retrying in {wait_seconds:.1f}s: {file_info['fname']} ({attempt}/{max_retries})")
            time.sleep(wait_seconds)

    return False


def build_tree_lines(root_dir: str) -> List[str]:
    root = Path(root_dir)
    if not root.exists():
        return [f"{root_dir} (not found)"]

    lines = [root.name + "/"]

    def walk(directory: Path, prefix: str = "") -> None:
        entries = sorted(directory.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
        for index, entry in enumerate(entries):
            is_last = index == len(entries) - 1
            connector = "`-- " if is_last else "|-- "
            if entry.is_dir():
                lines.append(f"{prefix}{connector}{entry.name}/")
                walk(entry, prefix + ("    " if is_last else "|   "))
            else:
                size = entry.stat().st_size
                lines.append(f"{prefix}{connector}{entry.name} ({size} bytes)")

    walk(root)
    return lines


def print_and_save_tree(root_dir: str, output_file: str) -> None:
    lines = build_tree_lines(root_dir)
    content = "\n".join(lines)
    print("\nDownload directory tree:")
    print(content)
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(content + "\n")
    print(f"Directory tree saved to: {output_file}")


def main() -> None:
    global CONFIG
    CONFIG = load_config()

    download_dir = CONFIG["download_dir"]
    os.makedirs(download_dir, exist_ok=True)
    session = create_session()

    print("Starting batch download")
    print(f"Root path: {CONFIG['root_path']}")
    print(f"Download directory: {download_dir}")

    print("Scanning files...")
    files = get_all_files(
        session,
        CONFIG["root_path"],
        api_url=CONFIG["api"]["file_list_url"],
        state_file=cfg_file("scan_state"),
        error_log=cfg_file("error_log"),
        resume=bool(CONFIG["resume"]),
        request_delay=float(CONFIG["scan_request_delay"]),
        retries=int(CONFIG["max_scan_retries"]),
        retry_delay=float(CONFIG["retry_delay"]),
        timeout=int(CONFIG["timeout"]["list_directory"]),
    )
    if not files:
        print("No files found. Check root_path or authorization.")
        return

    print(f"Found {len(files)} files")
    progress_file = cfg_file("download_progress")
    progress = load_progress(progress_file)
    success_count = 0
    fail_count = 0
    skipped_count = 0

    for idx, file_info in enumerate(files, 1):
        fname = file_info["fname"]
        remote_path = file_info["path"]
        local_path = build_local_path(remote_path, fname)

        print(f"\n[{idx}/{len(files)}] Processing: {fname}")

        completed = progress["completed"].get(remote_path)
        if completed and os.path.exists(completed["local_path"]):
            print(f"  Already completed, skipped: {completed['local_path']}")
            skipped_count += 1
            continue

        if os.path.exists(local_path) and os.path.getsize(local_path) > 0:
            print(f"  File exists, recorded as completed: {local_path}")
            progress["completed"][remote_path] = {
                "fname": fname,
                "local_path": local_path,
                "size": os.path.getsize(local_path),
                "time": now(),
            }
            progress["failed"].pop(remote_path, None)
            save_progress(progress_file, progress)
            success_count += 1
            continue

        if download_with_retry(session, file_info, local_path):
            progress["completed"][remote_path] = {
                "fname": fname,
                "local_path": local_path,
                "size": os.path.getsize(local_path),
                "time": now(),
            }
            progress["failed"].pop(remote_path, None)
            success_count += 1
        else:
            progress["failed"][remote_path] = {
                "fname": fname,
                "local_path": local_path,
                "time": now(),
                "reason": "download failed after retries",
            }
            fail_count += 1

        save_progress(progress_file, progress)
        time.sleep(float(CONFIG["request_delay"]))

    print("\n" + "=" * 40)
    print(f"Done. Success: {success_count}, skipped: {skipped_count}, failed: {fail_count}")
    print(f"Files saved in: {download_dir}")
    print(f"Progress file: {progress_file}")
    print(f"Error log: {cfg_file('error_log')}")
    print_and_save_tree(download_dir, cfg_file("tree_output"))


if __name__ == "__main__":
    main()
