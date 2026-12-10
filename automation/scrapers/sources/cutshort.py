
# automation/scrapers/cutshort.py

import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from automation.scrapers.base import BaseScraper


class CutshortScraper(BaseScraper):

    SOURCE_NAME = "cutshort"

    # These selectors are initial candidates. Verify them against
    # the actual publicly accessible Cutshort HTML.
    CARD_SELECTORS = (
        ".job-card",
        "[data-testid='job-card']",
        "article",
    )

    TECH_KEYWORDS = (
        "developer",
        "engineer",
        "software",
        "frontend",
        "front-end",
        "backend",
        "back-end",
        "full stack",
        "fullstack",
        "python",
        "java",
        "javascript",
        "react",
        "node",
        "data analyst",
        "data scientist",
        "data engineer",
        "devops",
        "qa engineer",
        "automation tester",
        "machine learning",
        "artificial intelligence",
        "cloud engineer",
        "mobile developer",
        "android",
        "ios",
        "cybersecurity",
    )

    JUNIOR_KEYWORDS = (
        "fresher",
        "junior",
        "entry level",
        "entry-level",
        "graduate",
        "trainee",
        "associate",
    )

    EXPERIENCE_PATTERN = re.compile(
        r"(\d+(?:\.\d+)?)\s*"
        r"(?:-|to)\s*"
        r"(\d+(?:\.\d+)?)\s*years?",
        re.IGNORECASE,
    )

    EXPERIENCE_SINGLE_PATTERN = re.compile(
        r"(\d+(?:\.\d+)?)\s*\+?\s*years?",
        re.IGNORECASE,
    )

    def parse(self, content: str) -> List[Dict[str, Any]]:
        """
        Parse public Cutshort job listing HTML into standardized records.
        """

        if not content:
            return []

        soup = BeautifulSoup(content, "html.parser")

        jobs = []

        cards = []

        for selector in self.CARD_SELECTORS:
            cards = soup.select(selector)
            if cards:
                break

        for card in cards:

            job = self._parse_job_card(card)

            if job is not None:
                jobs.append(job)

        return jobs

    def _parse_job_card(
        self,
        card
    ) -> Optional[Dict[str, Any]]:

        title_element = card.select_one(
            "h1, h2, h3, [data-testid='job-title']"
        )

        if not title_element:
            return None

        title = title_element.get_text(" ", strip=True)

        if not title:
            return None

        description_element = card.select_one(
            ".description, "
            "[data-testid='job-description'], "
            "[class*='description']"
        )

        company_element = card.select_one(
            ".company-name, "
            "[data-testid='company-name'], "
            "[class*='company-name']"
        )

        location_element = card.select_one(
            ".location, "
            "[data-testid='location'], "
            "[class*='location']"
        )

        salary_element = card.select_one(
            ".salary, "
            "[data-testid='salary'], "
            "[class*='salary']"
        )

        link_element = card.select_one("a[href]")

        description = self._get_text(description_element)
        organization_name = self._get_text(company_element)
        location = self._get_text(location_element)
        salary_text = self._get_text(salary_element)

        source_url = None

        if link_element:
            source_url = urljoin(
                self.base_url,
                link_element.get("href", "")
            )

        experience_min, experience_max = (
            self.extract_experience(
                f"{title} {description}"
            )
        )

        if not self.is_junior_job(
            title,
            experience_max
        ):
            return None

        return {
            "organization_name": organization_name,
            "title": title,
            "description": description,
            "experience_min": experience_min,
            "experience_max": experience_max,
            "salary_text": salary_text,
            "location": location,
            "source_url": source_url,
            "source_name": self.SOURCE_NAME,
        }

    @staticmethod
    def _get_text(element) -> Optional[str]:

        if not element:
            return None

        value = element.get_text(" ", strip=True)

        return value or None

    @classmethod
    def extract_experience(
        cls,
        text: str
    ) -> Tuple[Optional[float], Optional[float]]:
        """
        Extract experience range from job title and description.

        Examples:
            0-2 years -> (0.0, 2.0)
            1 to 3 years -> (1.0, 3.0)
            2 years -> (2.0, 2.0)
            Not specified -> (None, None)
        """

        if not text:
            return None, None

        match = cls.EXPERIENCE_PATTERN.search(text)

        if match:
            minimum = float(match.group(1))
            maximum = float(match.group(2))

            return minimum, maximum

        match = cls.EXPERIENCE_SINGLE_PATTERN.search(text)

        if match:
            years = float(match.group(1))
            return years, years

        return None, None

    @classmethod
    def is_junior_job(
        cls,
        title: str,
        experience_max: Optional[float]
    ) -> bool:
        """
        Include relevant tech roles that are explicitly junior/fresher
        or have a stated maximum experience of two years.
        """

        normalized_title = title.lower()

        is_tech_job = any(
            keyword in normalized_title
            for keyword in cls.TECH_KEYWORDS
        )

        if not is_tech_job:
            return False

        explicitly_junior = any(
            keyword in normalized_title
            for keyword in cls.JUNIOR_KEYWORDS
        )

        experience_is_junior = (
            experience_max is not None
            and experience_max <= 2
        )

        return explicitly_junior or experience_is_junior
