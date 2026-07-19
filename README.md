# GenesCloud WebCrawler

[![English](https://img.shields.io/badge/Language-English-blue)](README.md)
[![中文](https://img.shields.io/badge/语言-中文-green)](README_zh.md)

A Python crawler for batch scanning and downloading files from GenesCloud. It supports BFS directory traversal, automatic retries, resumable scan state, resumable download progress, and a final tree view of the downloaded folder.

## Features

- Save downloaded files with the remote directory structure preserved
- Retry network errors and 5xx responses while scanning directories
- Re-fetch temporary download links and retry failed downloads
- Save scan state to `scan_state.json`
- Save download progress to `download_progress.json`
- Record errors to `crawler_errors.jsonl`
- Print and save the final download tree to `download_tree.txt`

## Requirements

- Python 3.10+
- requests

Install dependencies:

```bash
pip install -r requirements.txt
```

## Configuration

Copy the example config before first use:

```bash
copy config.example.json config.json
```

On macOS / Linux:

```bash
cp config.example.json config.json
```

Then edit `config.json`:

```json
{
  "root_path": "data/user/your-username/work/",
  "headers": {
    "authorization": "Bearer YOUR_TOKEN_HERE"
  }
}
```

You can also avoid writing the token into `config.json` and use an environment variable instead:

```bash
set GENESCLOUD_AUTHORIZATION=Bearer YOUR_TOKEN_HERE
```

PowerShell:

```powershell
$env:GENESCLOUD_AUTHORIZATION="Bearer YOUR_TOKEN_HERE"
```

`config.json` is ignored by Git to prevent accidentally committing your personal token.

## Usage

```bash
python crawler.py
```

Runtime files:

- `downloads/`: downloaded files
- `scan_state.json`: scan state for resuming directory traversal
- `download_progress.json`: download progress
- `crawler_errors.jsonl`: error log
- `download_tree.txt`: final download directory tree

These runtime files are ignored by Git.

## Main Config Options

| Option | Description |
| --- | --- |
| `root_path` | Remote GenesCloud root path |
| `download_dir` | Local download directory |
| `request_delay` | Delay in seconds after each file download |
| `scan_request_delay` | Delay in seconds after each directory scan |
| `max_download_retries` | Max retries for each failed file download |
| `max_scan_retries` | Max retries for each failed directory scan |
| `retry_delay` | Base retry delay in seconds; increases by attempt number |
| `resume` | Whether to resume scanning from `scan_state.json` |
| `preserve_remote_tree` | Whether to preserve the remote directory structure locally |

## Before Pushing To GitHub

Check the working tree:

```bash
git status
```

Make sure these files are not committed:

- `config.json`
- `downloads/`
- `scan_state.json`
- `download_progress.json`
- `crawler_errors.jsonl`
- `download_tree.txt`

If any of them were already tracked by Git, remove them from the index:

```bash
git rm --cached config.json scan_state.json download_progress.json crawler_errors.jsonl download_tree.txt
git rm -r --cached downloads
```

## Project Files

- `crawler.py`: main entry point; loads config, scans files, downloads files, and prints the directory tree
- `BFS.py`: BFS directory scanning, scan-state persistence, and scan retry handling
- `download.py`: temporary download-link retrieval and streaming file download
- `config_loader.py`: loads and merges `config.json`
- `config.example.json`: safe config template for committing to the repository
