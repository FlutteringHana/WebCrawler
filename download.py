import json
import os
from urllib.parse import quote

import requests
from requests.exceptions import ConnectionError, HTTPError, RequestException, Timeout


DOWNLOAD_LINK_API = "https://www.genescloud.cn/api/v2/manager/file_handle/download_file/{path}"


def get_download_link(
    session: requests.Session,
    file_path: str,
    *,
    api_template: str = DOWNLOAD_LINK_API,
    timeout: int = 30,
) -> str | None:
    encoded_path = quote(file_path, safe="/")
    download_api = api_template.format(path=encoded_path)

    try:
        resp = session.get(download_api, timeout=timeout)
        resp.raise_for_status()

        try:
            data = resp.json()
        except json.JSONDecodeError:
            print(f"Download-link API returned non-JSON content: {file_path}")
            print(f"Response preview: {resp.text[:200]}")
            return None

        if data.get("code") != 2000:
            print(f"Download-link business error ({data.get('code')}): {data.get('message')} | {file_path}")
            return None

        down_link = data.get("payload", {}).get("down_link")
        if not down_link:
            print(f"No down_link found in response: {file_path}")
            return None
        return down_link

    except HTTPError as e:
        status_code = e.response.status_code if e.response is not None else None
        print(f"Failed to get download link, HTTP {status_code}: {file_path}")
        if status_code in (401, 403):
            print("Authorization may be expired. Update your token.")
        return None
    except Timeout:
        print(f"Timed out while getting download link: {file_path}")
        return None
    except ConnectionError:
        print(f"Connection failed while getting download link: {file_path}")
        return None
    except RequestException as e:
        print(f"Request error while getting download link: {file_path} | {e}")
        return None


def download_file(session: requests.Session, down_link: str, local_filename: str, *, timeout: int = 60) -> bool:
    os.makedirs(os.path.dirname(local_filename) or ".", exist_ok=True)
    tmp_filename = f"{local_filename}.part"
    oss_headers = {
        "User-Agent": session.headers.get("User-Agent", "Mozilla/5.0"),
        "Referer": "https://www.genescloud.cn/",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
    }

    try:
        with requests.get(down_link, headers=oss_headers, stream=True, timeout=timeout) as resp:
            resp.raise_for_status()
            with open(tmp_filename, "wb") as f:
                for chunk in resp.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        f.write(chunk)

        if os.path.getsize(tmp_filename) == 0:
            os.remove(tmp_filename)
            print(f"Download failed, empty file: {local_filename}")
            return False

        os.replace(tmp_filename, local_filename)
        print(f"Downloaded: {local_filename}")
        return True

    except Exception as e:
        if os.path.exists(tmp_filename):
            try:
                os.remove(tmp_filename)
            except OSError:
                pass
        print(f"Download failed: {local_filename} | {e}")
        return False
