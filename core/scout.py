"""Search public GitHub repositories for permissively licensed inspiration."""

from __future__ import annotations

import base64
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

from core.settings import load_config

_MOCK_REPOSITORIES = [
    {
        "full_name": "example-org/algorithm-patterns",
        "html_url": "https://github.com/example-org/algorithm-patterns",
        "description": "Small deterministic algorithms and data utilities.",
        "license": {"spdx_id": "MIT"},
        "stargazers_count": 42,
        "readme": (
            "Use clear inputs, deterministic outputs, and focused tests.\n"
            "```python\nresult = list(dict.fromkeys(items))\n```"
        ),
    },
    {
        "full_name": "example-org/restricted-patterns",
        "html_url": "https://github.com/example-org/restricted-patterns",
        "description": "A repository excluded by its license.",
        "license": {"spdx_id": "GPL-3.0"},
        "stargazers_count": 10,
        "readme": "Not eligible.",
    },
]


class GitHubScout:
    """Fetch metadata and bounded documentation; never execute remote content."""

    def __init__(
        self,
        token: str | None = None,
        *,
        offline: bool = False,
        allowed_licenses: list[str] | None = None,
        timeout: float = 10.0,
    ) -> None:
        config = load_config()
        self.token = token or os.environ.get("GITHUB_TOKEN")
        self.offline = offline
        self.allowed_licenses = set(allowed_licenses or config["allowed_licenses"])
        self.timeout = timeout

    def _get_json(self, url: str) -> dict:
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "EvoCore-open-source-scout",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        request = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read(1_000_000))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"GitHub API request failed: {exc}") from exc

    def search(self, capability: str, limit: int = 5) -> list[dict]:
        """Return repositories with allowed SPDX licenses and a README excerpt."""
        if self.offline:
            repos = _MOCK_REPOSITORIES
        else:
            if not self.token:
                raise RuntimeError("GITHUB_TOKEN is required for online scouting")
            repos = self._search_repositories(capability, limit)

        results = []
        for repo in repos:
            license_info = repo.get("license") or {}
            spdx_id = license_info.get("spdx_id")
            if spdx_id not in self.allowed_licenses:
                continue
            readme = repo.get("readme")
            if readme is None and not self.offline:
                readme = self._readme_excerpt(repo["full_name"])
            results.append(
                {
                    "full_name": repo["full_name"],
                    "html_url": repo["html_url"],
                    "description": (repo.get("description") or "")[:500],
                    "license": spdx_id,
                    "stars": repo.get("stargazers_count", 0),
                    "excerpt": self._safe_excerpt(readme or ""),
                    "code_snippets": self._code_snippets(readme or ""),
                }
            )
            if len(results) >= limit:
                break
        return results

    def _search_repositories(self, capability: str, limit: int) -> list[dict]:
        query = f"{capability} in:name,description,readme"
        repos: dict[str, dict] = {}
        for license_id in sorted(self.allowed_licenses):
            params = urllib.parse.urlencode(
                {"q": f"{query} license:{license_id}", "sort": "stars", "order": "desc", "per_page": min(limit, 10)}
            )
            response = self._get_json(
                f"https://api.github.com/search/repositories?{params}"
            )
            for repo in response.get("items", []):
                full_name = repo.get("full_name")
                if full_name and full_name not in repos:
                    repos[full_name] = repo
        return list(repos.values())

    def _readme_excerpt(self, full_name: str) -> str:
        encoded_name = urllib.parse.quote(full_name, safe="/")
        try:
            response = self._get_json(
                f"https://api.github.com/repos/{encoded_name}/readme"
            )
        except RuntimeError:
            return ""
        if response.get("encoding") != "base64":
            return ""
        try:
            return base64.b64decode(response.get("content", "")).decode(
                "utf-8", errors="replace"
            )
        except (ValueError, base64.binascii.Error):
            return ""

    @staticmethod
    def _safe_excerpt(text: str, max_chars: int = 3000) -> str:
        text = re.sub(r"<[^>]*>", " ", text)
        text = re.sub(r"\s+", " ", text)
        return text[:max_chars].strip()

    @staticmethod
    def _code_snippets(readme: str, max_snippets: int = 3) -> list[str]:
        """Return bounded fenced examples as plain text; never execute them."""
        snippets = re.findall(
            r"```(?:python|py)?\s*\n(.*?)```",
            readme,
            re.IGNORECASE | re.DOTALL,
        )
        return [
            GitHubScout._safe_excerpt(snippet, 800)
            for snippet in snippets[:max_snippets]
        ]


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capability")
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    print(json.dumps(GitHubScout(offline=args.offline).search(args.capability), indent=2))


if __name__ == "__main__":
    main()
