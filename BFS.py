import json
import os
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple

import requests
from requests.exceptions import ConnectionError, HTTPError, RequestException, Timeout


API_URL = "https://www.genescloud.cn/api/v2/manager/file_list/"
DEFAULT_TIMEOUT = 30
DEFAULT_RETRIES = 3
DEFAULT_RETRY_DELAY = 2


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def append_jsonl(filename: str, record: Dict[str, Any]) -> None:
    if not filename:
        return
    parent = os.path.dirname(filename)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(filename, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def save_scan_state(
    filename: str,
    root_path: Optional[str],
    queue: List[Optional[str]],
    visited: Set[str],
    all_files: List[Dict[str, str]],
    failed_dirs: List[Dict[str, Any]],
) -> None:
    if not filename:
        return

    state = {
        "updated_at": _now(),
        "root_path": root_path,
        "queue": queue,
        "visited": sorted(visited),
        "all_files": all_files,
        "failed_dirs": failed_dirs,
    }
    tmp_file = f"{filename}.tmp"
    parent = os.path.dirname(filename)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(tmp_file, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    os.replace(tmp_file, filename)


def load_scan_state(
    filename: str,
    root_path: Optional[str],
) -> Optional[Tuple[List[Optional[str]], Set[str], List[Dict[str, str]], List[Dict[str, Any]]]]:
    if not filename or not os.path.exists(filename):
        return None

    try:
        with open(filename, "r", encoding="utf-8") as f:
            state = json.load(f)
    except (OSError, json.JSONDecodeError):
        return None

    if state.get("root_path") != root_path:
        return None

    queue = state.get("queue") or []
    failed_dirs = state.get("failed_dirs") or []
    retry_dirs = [item["path"] for item in failed_dirs if isinstance(item, dict) and "path" in item]
    return retry_dirs + queue, set(state.get("visited") or []), state.get("all_files") or [], failed_dirs


def reconnect_session(session: requests.Session) -> None:
    try:
        session.close()
    except Exception:
        pass


def fetch_directory_contents(
    session: requests.Session,
    path: Optional[str] = None,
    *,
    api_url: str = API_URL,
    retries: int = DEFAULT_RETRIES,
    retry_delay: float = DEFAULT_RETRY_DELAY,
    timeout: int = DEFAULT_TIMEOUT,
    error_log: str = "crawler_errors.jsonl",
) -> Optional[List[Dict[str, Any]]]:
    payload = {"filetype": "personal"}
    if path is not None:
        payload["file_path"] = path

    last_error = ""
    for attempt in range(1, retries + 1):
        try:
            response = session.post(api_url, json=payload, timeout=timeout)
            response.raise_for_status()
            data = response.json()

            if data.get("code") != 2000:
                message = data.get("message")
                append_jsonl(error_log, {
                    "time": _now(),
                    "stage": "list_directory",
                    "path": path,
                    "attempt": attempt,
                    "error": f"business code {data.get('code')}: {message}",
                })
                print(f"Business error (code: {data.get('code')}): {message}")
                return None

            return data.get("payload", [])

        except HTTPError as e:
            status_code = e.response.status_code if e.response is not None else None
            last_error = f"HTTP {status_code}"
            append_jsonl(error_log, {
                "time": _now(),
                "stage": "list_directory",
                "path": path,
                "attempt": attempt,
                "error": last_error,
            })
            if status_code in (401, 403):
                print(f"Authorization failed ({status_code}): {path}. Update your token.")
                return None
            if status_code and status_code < 500:
                print(f"HTTP error {status_code}: {path}")
                return None

        except Timeout:
            last_error = "request timeout"
            append_jsonl(error_log, {
                "time": _now(),
                "stage": "list_directory",
                "path": path,
                "attempt": attempt,
                "error": last_error,
            })

        except ConnectionError as e:
            last_error = f"connection error: {e}"
            append_jsonl(error_log, {
                "time": _now(),
                "stage": "list_directory",
                "path": path,
                "attempt": attempt,
                "error": last_error,
            })

        except ValueError as e:
            print(f"JSON decode failed: {path} | {e}")
            append_jsonl(error_log, {
                "time": _now(),
                "stage": "list_directory",
                "path": path,
                "attempt": attempt,
                "error": f"json decode error: {e}",
            })
            return None

        except RequestException as e:
            last_error = f"request error: {e}"
            append_jsonl(error_log, {
                "time": _now(),
                "stage": "list_directory",
                "path": path,
                "attempt": attempt,
                "error": last_error,
            })

        if attempt < retries:
            reconnect_session(session)
            wait_seconds = retry_delay * attempt
            print(f"Scan failed, retrying in {wait_seconds:.1f}s: {path} ({attempt}/{retries})")
            time.sleep(wait_seconds)

    print(f"Scan failed and was recorded, skipping: {path} | {last_error}")
    return None


def get_all_files(
    session: requests.Session,
    root_path: Optional[str] = None,
    *,
    api_url: str = API_URL,
    state_file: str = "scan_state.json",
    error_log: str = "crawler_errors.jsonl",
    resume: bool = True,
    save_every: int = 1,
    request_delay: float = 0.5,
    retries: int = DEFAULT_RETRIES,
    retry_delay: float = DEFAULT_RETRY_DELAY,
    timeout: int = DEFAULT_TIMEOUT,
) -> List[Dict[str, str]]:
    loaded = load_scan_state(state_file, root_path) if resume else None
    if loaded:
        queue, visited, all_files, failed_dirs = loaded
        print(f"Resumed scan: {len(all_files)} files, {len(queue)} directories in queue")
    else:
        queue = [root_path]
        visited = set()
        all_files = []
        failed_dirs = []

    scanned_count = 0
    while queue:
        current_path = queue.pop(0)
        visit_key = current_path if current_path else "/"
        if visit_key in visited:
            continue

        items = fetch_directory_contents(
            session,
            current_path,
            api_url=api_url,
            retries=retries,
            retry_delay=retry_delay,
            timeout=timeout,
            error_log=error_log,
        )
        if items is None:
            failed_dirs.append({
                "path": current_path,
                "time": _now(),
                "reason": "fetch_directory_contents returned None",
            })
            save_scan_state(state_file, root_path, queue, visited, all_files, failed_dirs)
            continue

        visited.add(visit_key)
        for item in items:
            if item.get("type") == "directory":
                queue.append(item["path"])
            else:
                all_files.append({
                    "fname": item.get("fname", os.path.basename(item.get("path", ""))),
                    "path": item["path"],
                })

        scanned_count += 1
        if scanned_count % save_every == 0:
            save_scan_state(state_file, root_path, queue, visited, all_files, failed_dirs)

        print(f"Scanned: {current_path or 'root'} | files: {len(all_files)} | queue: {len(queue)}")
        time.sleep(request_delay)

    save_scan_state(state_file, root_path, queue, visited, all_files, failed_dirs)
    if failed_dirs:
        print(f"{len(failed_dirs)} directories failed. Details saved in {state_file}.")
    return all_files
