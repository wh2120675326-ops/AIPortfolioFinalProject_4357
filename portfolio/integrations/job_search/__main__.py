from __future__ import annotations

import argparse
from dotenv import load_dotenv

from .services import (ROOT, AppError, GoogleAuthError, open_sheet, parse_prompt,
                       fetch_jobs, filter_jobs, write_sheet)


def main():
    load_dotenv(ROOT / '.env')
    parser = argparse.ArgumentParser(description='Search Adzuna jobs and append results to Google Sheets')
    parser.add_argument('prompt', nargs='?', help='Job search request in English or Chinese')
    parser.add_argument('--limit', type=int, default=20, help='Maximum candidate jobs, 1-200 (default: 20)')
    parser.add_argument('--dry-run', action='store_true', help='Preview using OpenAI and Adzuna without accessing Google Sheets')
    parser.add_argument('--check-google', action='store_true', help='Sign in to Google and check the worksheet without OpenAI or Adzuna')
    parser.add_argument('--batch', action='store_true', help='Run a single search; default mode is a continuous two-agent chat')
    args = parser.parse_args()
    if not 1 <= args.limit <= 200:
        parser.error('--limit must be between 1 and 200')
    try:
        if args.check_google:
            if args.dry_run or args.prompt:
                raise AppError('Use --check-google without a prompt or --dry-run.')
            sheet = open_sheet()
            print(f'Google connected. Worksheet: {sheet.title} (gid={sheet.id})')
            print('Header check passed. No data written; edit permission has not been verified.')
            return 0
        if not args.batch and not args.dry_run:
            from .agents import run_chat
            return run_chat(initial_prompt=args.prompt, limit=args.limit)
        prompt = (args.prompt or input('Enter your job search request: ')).strip()
        if not prompt:
            raise AppError('Job search request cannot be empty.')
        sheet = None if args.dry_run else open_sheet()
        query = parse_prompt(prompt)
        print('Parsed search criteria:')
        print(query.model_dump_json(indent=2))
        if query.unsupported_requirements:
            print('Search stopped: the following requirements cannot be reliably enforced:')
            for requirement in query.unsupported_requirements:
                print(f'  - {requirement}')
            print('Please use supported criteria: keywords, location, annual salary, full-time status, permanent contracts, and listing age.')
            return 2
        jobs = fetch_jobs(query, args.limit)
        print(f'Retrieved {len(jobs)} candidates. Reviewing each match:')
        jobs = filter_jobs(jobs, query, prompt)
        print(f'Retained {len(jobs)} jobs after review:')
        for job in jobs:
            print(f"- {job.get('title', '')} | {(job.get('company') or {}).get('display_name', '')} | {job.get('redirect_url', '')}")
        if args.dry_run:
            print('Preview complete. Google Sheets was not accessed or modified.')
        elif jobs:
            count = write_sheet(jobs, query, prompt, sheet=sheet)
            print(f'Added {count} jobs; skipped {len(jobs) - count} duplicates.')
        else:
            print('No jobs passed review. No data was written to Google Sheets.')
        return 0
    except (KeyboardInterrupt, EOFError):
        print('\nCancelled.')
        return 130
    except Exception as exc:
        # Never print third-party exception text: request URLs may contain API keys.
        if isinstance(exc, (AppError, GoogleAuthError)):
            print(f'Error: {exc}')
        else:
            print(f'Operation failed ({type(exc).__name__}). Check model access, quota, network, Google credentials, and worksheet permissions.')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
