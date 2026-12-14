
import logging
import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from automation.scrapers.base import (
    BaseScraper,
    RateLimitedError,
    AccessDeniedError,
    NetworkTimeoutError,
)

from automation.scrapers.registry import register_scraper

logger = logging.getLogger(__name__)


class CutshortScraper(BaseScraper):

    def fetch(self, url: str) -> str:
        """Fetch HTML from Cutshort."""

        try:
            response = requests.get(
                url,
                timeout=30,
                headers={"User-Agent": "Mozilla/5.0"},
            )

            if response.status_code == 429:
                raise RateLimitedError("Rate limit reached")

            if response.status_code == 403:
                raise AccessDeniedError("Access denied")

            response.raise_for_status()
            return response.text

        except requests.exceptions.Timeout as exc:
            raise NetworkTimeoutError("Request timed out") from exc

    def _get_text(self, element) -> str:
        """Extract text and normalize whitespace."""

        if element is None:
            return ""

        text = element.get_text(separator=" ", strip=True)

        return re.sub(r"\s+", " ", text).strip()

    @staticmethod
    def extract_experience(
        text: Optional[str],
    ) -> Tuple[Optional[float], Optional[float]]:

        if not text:
            return None, None

        text = text.lower()

        match = re.search(
            r"(\d+(?:\.\d+)?)\s*(?:-|to)\s*"
            r"(\d+(?:\.\d+)?)\s*(?:years?|yrs?)",
            text,
        )

        if match:
            return float(match.group(1)), float(match.group(2))

        match = re.search(
            r"(\d+(?:\.\d+)?)\s*(?:years?|yrs?)"
            r"(?:\s+of)?\s+experience",
            text,
        )

        if match:
            value = float(match.group(1))
            return value, value

        return None, None

    def parse(self, content: str) -> List[Dict[str, Any]]:

        if not content or not content.strip():
            return []

        soup = BeautifulSoup(content, "html.parser")

        jobs = []

        for card in soup.select(".job-card"):

            title = self._get_text(card.select_one("h2, h3"))

            if not title:
                continue

            # Exclude senior jobs
            if re.search(
                r"\b(senior|sr\.?|lead|principal|staff|director|head)\b",
                title,
                re.IGNORECASE,
            ):
                continue

            # Exclude non-technical jobs
            non_tech_keywords = [
                "marketing",
                "sales executive",
                "business development",
                "human resources",
                "recruiter",
                "accountant",
                "customer support",
            ]

            if any(word in title.lower() for word in non_tech_keywords):
                continue

            organization_name = (
                self._get_text(card.select_one(".company-name")) or None
            )

            description = (
                self._get_text(card.select_one(".description")) or None
            )

            salary_text = (
                self._get_text(card.select_one(".salary")) or None
            )

            location = (
                self._get_text(card.select_one(".location")) or None
            )

            experience_min, experience_max = (
                self.extract_experience(description)
            )

            link = card.select_one("a[href]")

            source_url = (
                urljoin(self.base_url, link["href"])
                if link else None
            )

            jobs.append({
                "organization_name": organization_name,
                "title": title,
                "description": description,
                "experience_min": experience_min,
                "experience_max": experience_max,
                "salary_text": salary_text,
                "location": location,
                "source_url": source_url,
                "source_name": "cutshort",
            })

        return jobs


# Register Cutshort scraper
register_scraper("cutshort", CutshortScraper)
