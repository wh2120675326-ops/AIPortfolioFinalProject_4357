# Original offline tests, adapted only for the vendored import path.
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from portfolio.integrations.job_search.google_auth import GoogleAuthError, google_client


class OAuthTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.client = Path(self.temp.name) / 'client.json'
        self.token = Path(self.temp.name) / 'token.json'
        self.client.write_text(json.dumps({'web': {'client_id': 'test-client'}}))
        self.env = patch.dict(os.environ, {
            'JOB_SEARCH_HEADLESS': 'false',
            'GOOGLE_OAUTH_CLIENT_FILE': str(self.client),
            'GOOGLE_OAUTH_TOKEN_FILE': str(self.token)})
        self.env.start()
        self.addCleanup(self.env.stop)

    @patch('portfolio.integrations.job_search.google_auth.gspread.authorize')
    @patch('portfolio.integrations.job_search.google_auth.InstalledAppFlow')
    def test_web_fixed_callback_and_private_token(self, flow_class, authorize):
        creds = MagicMock()
        creds.to_json.return_value = '{"token":"test"}'
        flow = flow_class.from_client_config.return_value
        flow.run_local_server.return_value = creds
        google_client()
        self.assertEqual(flow.run_local_server.call_args.kwargs['port'], 8765)
        self.assertEqual(flow.run_local_server.call_args.kwargs['bind_addr'], '127.0.0.1')
        self.assertEqual(self.token.stat().st_mode & 0o777, 0o600)
        authorize.assert_called_once_with(creds)

    @patch('portfolio.integrations.job_search.google_auth.gspread.authorize')
    @patch('portfolio.integrations.job_search.google_auth.InstalledAppFlow')
    @patch('portfolio.integrations.job_search.google_auth.Credentials.from_authorized_user_file')
    def test_valid_token_avoids_browser(self, load, flow_class, authorize):
        self.token.write_text('{}')
        creds = load.return_value
        creds.client_id = 'test-client'
        creds.valid = True
        creds.to_json.return_value = '{}'
        google_client()
        flow_class.from_client_config.assert_not_called()
        authorize.assert_called_once_with(creds)

    @patch('portfolio.integrations.job_search.google_auth.gspread.authorize')
    @patch('portfolio.integrations.job_search.google_auth.InstalledAppFlow')
    @patch('portfolio.integrations.job_search.google_auth.Credentials.from_authorized_user_file')
    def test_expired_token_refresh(self, load, flow_class, authorize):
        self.token.write_text('{}')
        creds = load.return_value
        creds.client_id = 'test-client'
        creds.valid = False
        creds.refresh_token = 'test'
        creds.refresh.side_effect = lambda _: setattr(creds, 'valid', True)
        creds.to_json.return_value = '{}'
        google_client()
        creds.refresh.assert_called_once()
        flow_class.from_client_config.assert_not_called()

    @patch('portfolio.integrations.job_search.google_auth.InstalledAppFlow')
    def test_login_failure_does_not_expose_details(self, flow_class):
        flow_class.from_client_config.return_value.run_local_server.side_effect = RuntimeError('secret')
        with self.assertRaises(GoogleAuthError) as caught:
            google_client()
        self.assertNotIn('secret', str(caught.exception))
        self.assertFalse(self.token.exists())
