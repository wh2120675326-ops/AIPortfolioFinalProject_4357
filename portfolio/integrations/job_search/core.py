from __future__ import annotations

import html
import re
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field, model_validator

Country = Literal['at', 'au', 'be', 'br', 'ca', 'ch', 'de', 'es', 'fr', 'gb', 'in', 'it', 'mx', 'nl', 'nz', 'pl', 'sg', 'us', 'za']
HEADERS = ['job_id', 'country', 'title', 'company', 'location', 'salary_min',
           'salary_max', 'contract_type', 'contract_time', 'created', 'url',
           'description', 'search_prompt', 'retrieved_at_utc', 'salary_is_predicted',
           'match_reason']


class SearchQuery(BaseModel):
    country: Country = Field(description='Adzuna country code; use configured default unless user specifies a country.')
    keywords: str = Field(min_length=1, max_length=200, description='English job title and essential skills only.')
    location: str | None = Field(description='City/region in English; null if unspecified.')
    salary_min: int | None = Field(ge=0, description='Annual minimum salary in country local currency; null if unspecified.')
    salary_max: int | None = Field(ge=0, description='Annual maximum salary in country local currency; null if unspecified.')
    full_time: bool | None = Field(description='True for full-time only; null if unspecified.')
    permanent: bool | None = Field(description='True for permanent only; null if unspecified.')
    max_days_old: int | None = Field(ge=1, description='Maximum listing age in days; null if unspecified.')
    unsupported_requirements: list[str] = Field(description='Requirements not enforceable by these filters, e.g. remote, visa, internship, seniority, exclusions, part-time, hourly salary, or benefits. Explain in English.')

    @model_validator(mode='after')
    def salary_order(self):
        if self.salary_min is not None and self.salary_max is not None and self.salary_min > self.salary_max:
            raise ValueError('Minimum salary exceeds maximum salary')
        return self


def search_params(query: SearchQuery, page_size: int) -> dict:
    params = {'what': query.keywords, 'results_per_page': page_size, 'sort_by': 'relevance'}
    for key, value in {'where': query.location, 'salary_min': query.salary_min,
                       'salary_max': query.salary_max, 'max_days_old': query.max_days_old}.items():
        if value is not None:
            params[key] = value
    if query.full_time:
        params['full_time'] = 1
    if query.permanent:
        params['permanent'] = 1
    return params


def plain(value) -> str:
    return html.unescape(re.sub(r'<[^>]*>', '', str(value or '')))


def job_row(job: dict, country: str, prompt: str) -> list:
    return [str(job['id']), country, plain(job.get('title')),
            plain((job.get('company') or {}).get('display_name')),
            plain((job.get('location') or {}).get('display_name')),
            job.get('salary_min', ''), job.get('salary_max', ''),
            job.get('contract_type', ''), job.get('contract_time', ''),
            job.get('created', ''), job.get('redirect_url', ''),
            plain(job.get('description')), prompt,
            datetime.now(timezone.utc).isoformat(),
            str(job.get('salary_is_predicted', '')), job.get('match_reason', '')]


def validate_sheet(existing: list[list]) -> bool:
    """Return True for a completely empty sheet; never discard populated rows."""
    if not any(str(cell).strip() for row in existing for cell in row):
        return True
    header = list(existing[0])
    while header and header[-1] == '':
        header.pop()
    if header != HEADERS:
        raise ValueError('Worksheet headers do not match the project schema. Choose an empty worksheet or manually migrate legacy headers. Existing data will not be overwritten.')
    return False


def new_rows(jobs: list[dict], country: str, prompt: str, existing: list[list]) -> list[list]:
    validate_sheet(existing)
    seen = {(str(row[0]), row[1]) for row in existing[1:] if len(row) >= 2}
    rows = []
    for job in jobs:
        if not job.get('id'):
            continue
        key = (str(job['id']), country)
        if key not in seen:
            rows.append(job_row(job, country, prompt))
            seen.add(key)
    return rows
