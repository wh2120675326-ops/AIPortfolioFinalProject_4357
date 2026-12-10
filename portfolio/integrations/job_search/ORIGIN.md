# Runtime source

This package is copied from the owner's `Langchain_Job_Search/job_search` project.
The original project, its Git history, virtual environment, `.env`, and credentials
remain outside the deployable source. The terminal project is unchanged.

The existing `create_agent` graphs, Adzuna calls, prompt parser, match reviewer,
job cache, worksheet validation, and RAW deduplicated append are reused. The
runtime copy adds opt-in web parameters to enforce preview-only search, exact
button-authorized saves, one search per message, progress reporting, and
configurable timeouts. Headless OAuth never launches a browser and refreshes an
already-authorized private runtime token. No credentials are included here.

`portfolio/test_job_search_original_*.py` contains the original offline tests
adapted for this package's import path; browser-login tests explicitly select
non-headless mode. Web-specific tests are in `portfolio/test_job_search_web.py`.
