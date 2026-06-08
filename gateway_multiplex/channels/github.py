"""GitHub channel adapter."""

from typing import Any, Dict, Optional

import aiohttp

from gateway_multiplex.exceptions import NonRetryableError, RetryableError


class GitHubChannel:
    """Adapter for sending messages to GitHub as PR comments or issues."""

    def __init__(
        self,
        token: str,
        repo: str,
        issue_fallback: bool = True,
    ):
        self.token = token
        self.repo = repo
        self.issue_fallback = issue_fallback
        self.base_url = "https://api.github.com"

    @property
    def name(self) -> str:
        return "github"

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"token {self.token}",
            "Accept": "application/vnd.github.v3+json",
            "Content-Type": "application/json",
        }

    def _get_url(self, payload: Dict[str, Any]) -> Optional[str]:
        pr_number = payload.get("pr_number")
        work_type = payload.get("work_type", "")
        if pr_number:
            return f"{self.base_url}/repos/{self.repo}/issues/{pr_number}/comments"
        if work_type == "architecture" or self.issue_fallback:
            return f"{self.base_url}/repos/{self.repo}/issues"
        return None

    async def send(self, message: str, payload: Dict[str, Any]) -> bool:
        """Send a message to GitHub. Returns True on success."""
        url = self._get_url(payload)
        if url is None:
            raise NonRetryableError(
                "GitHub URL could not be determined from payload"
            )

        body = payload.get("body", message)
        data = {"body": body}
        if payload.get("title") and "issues" in url:
            data["title"] = payload["title"]

        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                json=data,
                headers=self._headers(),
                timeout=aiohttp.ClientTimeout(total=10),
            ) as response:
                if response.status == 400:
                    raise NonRetryableError(
                        f"GitHub 400 Bad Request for repo {self.repo}"
                    )
                if response.status not in (200, 201):
                    raise RetryableError(
                        f"GitHub returned {response.status}"
                    )
                return True

    async def health_check(self) -> bool:
        """Check if GitHub API is reachable."""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{self.base_url}/repos/{self.repo}",
                    headers=self._headers(),
                    timeout=aiohttp.ClientTimeout(total=5),
                ) as response:
                    return response.status == 200
        except Exception:
            return False
