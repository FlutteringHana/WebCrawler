import json
import os
from copy import deepcopy
from typing import Any, Dict


DEFAULT_CONFIG: Dict[str, Any] = {
    "root_path": "data/user/raulliuqian/work/",
    "download_dir": "./downloads",
    "request_delay": 1.0,
    "scan_request_delay": 0.5,
    "max_download_retries": 3,
    "max_scan_retries": 3,
    "retry_delay": 2.0,
    "timeout": {
        "list_directory": 30,
        "download_link": 30,
        "download_file": 60
    },
    "files": {
        "scan_state": "scan_state.json",
        "download_progress": "download_progress.json",
        "error_log": "crawler_errors.jsonl",
        "tree_output": "download_tree.txt"
    },
    "api": {
        "file_list_url": "https://www.genescloud.cn/api/v2/manager/file_list/",
        "download_link_url": "https://www.genescloud.cn/api/v2/manager/file_handle/download_file/{path}"
    },
    "headers": {
        "authorization": "",
        "referer": "https://www.genescloud.cn/project/data/ChartData",
        "accept": "application/json",
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36 Edg/150.0.0.0"
    },
    "resume": True,
    "preserve_remote_tree": True
}


def _merge_config(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    merged = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _merge_config(merged[key], value)
        else:
            merged[key] = value
    return merged


def load_config(filename: str = "config.json") -> Dict[str, Any]:
    config = deepcopy(DEFAULT_CONFIG)
    if os.path.exists(filename):
        with open(filename, "r", encoding="utf-8") as f:
            user_config = json.load(f)
        config = _merge_config(config, user_config)

    env_authorization = os.getenv("GENESCLOUD_AUTHORIZATION")
    if env_authorization:
        config["headers"]["authorization"] = env_authorization

    if not config["headers"].get("authorization"):
        raise ValueError(
            "Missing authorization. Set headers.authorization in config.json "
            "or set the GENESCLOUD_AUTHORIZATION environment variable."
        )

    return config
