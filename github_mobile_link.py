from __future__ import annotations

import json
import time
from dataclasses import dataclass
from urllib import error, request


GITHUB_API = "https://api.github.com"
MOBILE_LINK_FILENAME = "holy-hub-mobile-link.json"


@dataclass(frozen=True)
class GitHubMobileLink:
    url: str
    code: str
    updated_at: str
    title: str = "Holy Hub Music"

    def to_json(self) -> str:
        return json.dumps(
            {
                "url": self.url,
                "code": self.code,
                "updated_at": self.updated_at,
                "title": self.title,
            },
            ensure_ascii=False,
            indent=2,
        )


@dataclass(frozen=True)
class GitHubMobileLinkPublishResult:
    gist_id: str
    html_url: str
    raw_url: str


def now_stamp() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def github_request(method: str, path: str, token: str, payload: dict | None = None) -> dict:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = request.Request(
        f"{GITHUB_API}{path}",
        data=body,
        method=method,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "Holy-Hub",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    try:
        with request.urlopen(req, timeout=20) as response:
            text = response.read().decode("utf-8")
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub API error {exc.code}: {detail}") from exc
    except OSError as exc:
        raise RuntimeError(f"GitHub недоступен: {exc}") from exc
    return json.loads(text) if text else {}


def create_or_update_mobile_link_gist(
    token: str,
    gist_id: str,
    link: GitHubMobileLink,
) -> GitHubMobileLinkPublishResult:
    if not token.strip():
        raise RuntimeError("Нужен GitHub token с правом gist.")

    payload = {
        "description": "Holy Hub mobile music link",
        "public": False,
        "files": {
            MOBILE_LINK_FILENAME: {
                "content": link.to_json(),
            }
        },
    }

    if gist_id.strip():
        data = github_request("PATCH", f"/gists/{gist_id.strip()}", token.strip(), payload)
    else:
        data = github_request("POST", "/gists", token.strip(), payload)

    new_gist_id = str(data.get("id", gist_id)).strip()
    html_url = str(data.get("html_url", "")).strip()
    if not new_gist_id:
        raise RuntimeError("GitHub не вернул Gist ID.")

    raw_url = ""
    files = data.get("files", {})
    if isinstance(files, dict):
        file_data = files.get(MOBILE_LINK_FILENAME, {})
        if isinstance(file_data, dict):
            raw_url = str(file_data.get("raw_url", "")).strip()

    owner_login = ""
    owner = data.get("owner", {})
    if isinstance(owner, dict):
        owner_login = str(owner.get("login", "")).strip()
    if owner_login and new_gist_id:
        raw_url = f"https://gist.githubusercontent.com/{owner_login}/{new_gist_id}/raw/{MOBILE_LINK_FILENAME}"

    return GitHubMobileLinkPublishResult(new_gist_id, html_url, raw_url)
