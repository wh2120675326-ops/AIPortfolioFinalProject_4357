"""Real-model tests, including original-output parity and immutable artifacts."""
import ast
import hashlib
import json
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.conf import settings
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.core.management import call_command

from . import ml_service as ml


class OriginalModelTests(SimpleTestCase):
    def test_original_snapshot_and_download_are_exact(self):
        manifest = json.loads((ml.ROOT / 'manifest.json').read_text())['files']
        self.assertEqual(len(manifest), 6)
        with zipfile.ZipFile(settings.BASE_DIR / 'static/downloads/mis-4357-ml-original.zip') as archive:
            self.assertEqual(len(archive.namelist()), 7)
            for name, digest in manifest.items():
                with self.subTest(file=name):
                    original = settings.BASE_DIR / 'MIS_4357_ML' / name
                    saved = (ml.ROOT / name).read_bytes()
                    if original.is_file():  # The runtime snapshot also works without the local source directory.
                        self.assertEqual(original.read_bytes(), saved)
                    self.assertEqual(hashlib.sha256(saved).hexdigest(), digest)
                    self.assertEqual(archive.read('MIS_4357_ML_original/' + name), saved)
        self.assertEqual((ml.ROOT / 'outputs/confusion_matrix.png').read_bytes(),
                         (settings.BASE_DIR / 'static/images/projects/game-ratings-original-confusion-matrix.png').read_bytes())

    def test_original_result_is_read_from_saved_workbook(self):
        data = ml.dataset()
        self.assertEqual((len(data.train), len(data.test), len(data.features), data.k), (1895, 500, 32, 10))
        self.assertNotIn('Target', data.features)
        self.assertNotIn('title', data.features)
        self.assertIn('strong_janguage', data.features)
        self.assertEqual(data.original_report['correct'], 403)
        self.assertEqual(data.original_report['overlap_unique_rows'], 21)

    def test_runtime_reproduces_all_original_predictions(self):
        report = ml.model_bundle()[1]
        self.assertTrue(report['matches_original'])
        self.assertEqual(report['agreement_count'], 500)
        self.assertEqual(report['accuracy_percent'], ml.dataset().original_report['accuracy_percent'])
        self.assertEqual(report['confusion_matrix'], ml.dataset().original_report['confusion_matrix'])

    def test_model_initializes_once_with_concurrent_requests(self):
        from sklearn.neighbors import KNeighborsClassifier
        original = KNeighborsClassifier.fit
        def fitting(model, x, y):
            self.assertEqual(len(x), 1895)  # Test rows must never be used for fitting.
            self.assertEqual(tuple(x.columns), ml.dataset().features)
            return original(model, x, y)
        with patch.object(ml, '_MODEL', None), patch.object(KNeighborsClassifier, 'fit', autospec=True, side_effect=fitting) as fit:
            with ThreadPoolExecutor(max_workers=4) as pool:
                bundles = list(pool.map(lambda _: ml.model_bundle(), range(4)))
            self.assertEqual(fit.call_count, 1)
            self.assertTrue(all(item is bundles[0] for item in bundles))
            ml.predict(ml.sample(0)['features'])
            self.assertEqual(fit.call_count, 1)

    def test_feature_column_order_is_preserved_despite_json_order(self):
        values = ml.sample(0)['features']
        reversed_values = dict(reversed(list(values.items())))
        self.assertEqual(ml.predict(values)['prediction'], ml.predict(reversed_values)['prediction'])

    def test_prediction_does_not_write_original_files(self):
        before = {p: p.read_bytes() for p in ml.ROOT.rglob('*') if p.is_file()}
        result = ml.predict(ml.sample(0)['features'], 0)
        self.assertEqual(result['prediction']['name'], 'Teen')
        for p, content in before.items():
            self.assertEqual(p.read_bytes(), content)

    def test_sample_target_is_never_an_input(self):
        example = ml.sample(0)
        self.assertNotIn('Target', example)
        self.assertNotIn('Target', example['features'])
        result = ml.predict(example['features'], 0)
        self.assertEqual(result['sample_comparison']['actual'], 'Teen')
        changed = dict(example['features']); changed['console'] = 1 - changed['console']
        self.assertIsNone(ml.predict(changed, 0)['sample_comparison'])

    def test_validation_rejects_missing_extra_or_nonbinary_inputs(self):
        values = ml.sample(0)['features']
        bad = [None, [], {**values, 'Target': 4}, {k: v for k, v in values.items() if k != 'console'}]
        bad.extend({**values, 'console': value} for value in [True, False, 0.0, 2, -1, '1', None])
        with patch.object(ml, 'model_bundle') as init:
            for item in bad:
                with self.subTest(item=item), self.assertRaises(ml.InputError):
                    ml.predict(item)
            init.assert_not_called()

    def test_integrity_failure_is_reported_without_overwriting(self):
        # Use an isolated fake snapshot, not the user's files.
        with TemporaryDirectory() as directory:
            path = Path(directory)
            (path / 'manifest.json').write_text('{"files":{}}')
            (path / 'game_ratings_ml.py').write_text('k=999')
            with patch.object(ml, 'ROOT', path):
                with self.assertRaises(ml.ModelDataError):
                    ml.dataset.__wrapped__()
            self.assertEqual((path / 'game_ratings_ml.py').read_text(), 'k=999')


@override_settings(DEBUG=True)
class PredictionApiTests(SimpleTestCase):
    def setUp(self):
        self.client = Client()
        self.predict_url = '/projects/machine-learning/predict/'
        self.sample_url = '/projects/machine-learning/sample/'

    def post(self, payload, client=None, **headers):
        return (client or self.client).post(self.predict_url, json.dumps(payload), content_type='application/json', **headers)

    def test_real_prediction_and_original_comparison(self):
        example = self.client.get(self.sample_url, {'index': 0}).json()
        response = self.post({'features': example['features'], 'sample_index': 0})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['prediction']['name'], 'Teen')
        self.assertEqual(response.json()['sample_comparison']['original_prediction'], 'Teen')

    def test_csrf_enforced_and_valid_token_can_predict(self):
        strict = Client(enforce_csrf_checks=True)
        strict.get(self.sample_url, {'index': 0})
        body = {'features': ml.sample(0)['features']}
        self.assertEqual(self.post(body, strict).status_code, 403)
        token = strict.cookies['csrftoken'].value
        self.assertEqual(self.post(body, strict, HTTP_X_CSRFTOKEN=token).status_code, 200)

    def test_sample_get_does_not_initialize_model(self):
        with patch.object(ml, 'model_bundle') as initialize:
            data = self.client.get(self.sample_url, {'index': 2}).json()
            self.assertEqual(len(data['features']), 32)
            self.assertNotIn('actual', data)
            initialize.assert_not_called()

    def test_invalid_samples_and_bodies(self):
        for index in ['-1', '500', 'x', '1.5', '99999999999']:
            self.assertEqual(self.client.get(self.sample_url, {'index': index}).status_code, 400)
        for body in [[], {}, {'features': {}, 'k': 1}, {'features': ml.sample(0)['features'], 'sample_index': False}]:
            self.assertEqual(self.post(body).status_code, 400)
        self.assertEqual(self.client.post(self.predict_url, '{bad', content_type='application/json').status_code, 400)
        self.assertEqual(self.client.post(self.predict_url, 'x'*10001, content_type='application/json').status_code, 400)

    def test_safe_model_error_preserves_other_routes(self):
        with patch.object(ml, 'model_bundle', side_effect=ml.ModelDataError('/private/path secret')):
            response = self.post({'features': ml.sample(0)['features']})
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('private', response.content.decode())
        self.assertNotIn('secret', response.content.decode())

    def test_original_workbook_download_is_unchanged(self):
        response = self.client.get('/projects/machine-learning/original-predictions/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('attachment;', response['Content-Disposition'])
        self.assertEqual(b''.join(response.streaming_content), (ml.ROOT/'outputs/game_ratings_predictions.xlsx').read_bytes())


@override_settings(DEBUG=True)
class MlPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_portfolio', verbosity=0)

    def test_original_introduction_and_all_controls_without_training(self):
        with patch.object(ml, 'model_bundle') as init:
            response = self.client.get('/projects/machine-learning/')
        self.assertContains(response, '80.60%')
        self.assertContains(response, 'Original course project')
        self.assertContains(response, 'data-feature=', count=32)
        self.assertContains(response, 'data-ml-advanced')
        self.assertContains(response, 'data-console-status')
        self.assertContains(response, 'Advanced inputs · original console code')
        self.assertNotContains(response, 'Console flag</legend>')
        self.assertContains(response, 'original-confusion-matrix.png')
        self.assertNotContains(response, '[PLACEHOLDER:')
        init.assert_not_called()
        self.assertNotContains(self.client.get('/projects/pickleball-league/'), 'data-ml-demo')
        self.assertNotContains(self.client.get('/projects/langchain-agent/'), 'data-ml-demo')
