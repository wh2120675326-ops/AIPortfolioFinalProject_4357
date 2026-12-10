"""Original game-rating KNN, adapted for cached, read-only web predictions.

The original script is parsed for k, never imported: importing it would overwrite
its outputs and open a plotting window. Original data/order/feature treatment stay
unchanged. No test rows are used in fit().
"""
from __future__ import annotations

import ast
import csv
import hashlib
import json
from dataclasses import dataclass
from functools import lru_cache
from importlib.metadata import version
from pathlib import Path
from threading import Lock

ROOT = Path(__file__).resolve().parent / 'ml_original'
MODEL_LOCK = Lock()
PREDICT_LOCK = Lock()
_MODEL = None


class ModelDataError(Exception):
    pass


class InputError(Exception):
    pass


@dataclass(frozen=True)
class Dataset:
    features: tuple
    train: tuple
    test: tuple
    names: dict
    k: int
    original_predictions: tuple
    original_report: dict


def read_csv(name):
    with (ROOT / 'data' / name).open(newline='', encoding='utf-8-sig') as stream:
        reader = csv.DictReader(stream)
        return tuple(reader.fieldnames or ()), tuple(dict(row) for row in reader)


@lru_cache(maxsize=1)
def dataset():
    try:
        manifest = json.loads((ROOT / 'manifest.json').read_text())
        # Only a fixed set of local files is read. Manifest changes cannot select paths.
        for name in ('game_ratings_ml.py', 'data/game_ratings_train.csv', 'data/game_ratings_test.csv',
                     'data/game_ratings_target_names.csv', 'outputs/game_ratings_predictions.xlsx',
                     'outputs/confusion_matrix.png'):
            digest = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
            if manifest['files'].get(name) != digest:
                raise ModelDataError('The preserved original files failed their integrity check.')
        tree = ast.parse((ROOT / 'game_ratings_ml.py').read_text())
        values = [node.value.value for node in tree.body if isinstance(node, ast.Assign)
                  and any(isinstance(t, ast.Name) and t.id == 'k' for t in node.targets)
                  and isinstance(node.value, ast.Constant)]
        if len(values) != 1 or type(values[0]) is not int or values[0] < 1:
            raise ModelDataError('Original neighbor configuration is unavailable.')
        columns, train = read_csv('game_ratings_train.csv')
        test_columns, test = read_csv('game_ratings_test.csv')
        _, targets = read_csv('game_ratings_target_names.csv')
        features = tuple(key for key in columns if key not in ('title', 'Target'))
        names = {int(row['target_class']): {'name': row['target_name'], 'abbreviation': row['target_abbreviation']}
                 for row in targets}
        if columns != test_columns or len(features) != 32 or len(set(columns)) != len(columns):
            raise ModelDataError('The original feature columns are inconsistent.')
        if not train or not test or values[0] > len(train) or set(names) != {1, 2, 3, 4}:
            raise ModelDataError('The original dataset is incomplete.')
        for row in train + test:
            if any(row.get(key) not in ('0', '1') for key in features) or int(row['Target']) not in names:
                raise ModelDataError('The dataset contains unsupported feature values.')
        # Read the original saved outputs; no workbook is written or recalculated.
        from openpyxl import load_workbook
        workbook = load_workbook(ROOT / 'outputs' / 'game_ratings_predictions.xlsx', read_only=True, data_only=True)
        try:
            rows = list(workbook.active.iter_rows(values_only=True))
        finally:
            workbook.close()
        if rows[0] != ('title', 'prediction') or len(rows) != len(test) + 1:
            raise ModelDataError('The original prediction workbook does not match the test set.')
        reverse = {value['name']: code for code, value in names.items()}
        original_predictions = []
        cm = [[0] * 4 for _ in range(4)]
        for row, sample in zip(rows[1:], test):
            if row[0] != sample['title'] or row[1] not in reverse:
                raise ModelDataError('The original prediction order or label mapping is inconsistent.')
            code = reverse[row[1]]
            original_predictions.append(code)
            cm[int(sample['Target']) - 1][code - 1] += 1
        correct = sum(cm[i][i] for i in range(4))
        train_rows = {tuple(row[c] for c in columns) for row in train}
        test_rows = {tuple(row[c] for c in columns) for row in test}
        report = {
            'train_count': len(train), 'test_count': len(test), 'feature_count': len(features),
            'correct': correct, 'incorrect': len(test) - correct,
            'accuracy_percent': round(correct / len(test) * 100, 2), 'confusion_matrix': cm,
            'overlap_unique_rows': len(train_rows & test_rows),
            'overlap_test_rows': sum(tuple(row[c] for c in columns) in train_rows for row in test),
            'duplicate_test_rows': len(test) - len(test_rows),
            'class_counts': [{'code': code, **names[code],
                             'train': sum(int(row['Target']) == code for row in train),
                             'test': sum(int(row['Target']) == code for row in test)} for code in sorted(names)],
        }
        return Dataset(features, train, test, names, values[0], tuple(original_predictions), report)
    except ModelDataError:
        raise
    except Exception:
        raise ModelDataError('The original model files could not be loaded. Please contact the site owner.') from None


def feature_schema():
    data = dataset()
    labels = {'console': 'Console flag', 'strong_janguage': 'Strong language (source: strong_janguage)'}
    return [{'key': key, 'label': labels.get(key, key.replace('_', ' ').capitalize())} for key in data.features]


def sample(index):
    data = dataset()
    if type(index) is not int or not 0 <= index < len(data.test):
        raise InputError('Choose a valid original test example.')
    row = data.test[index]
    return {'index': index, 'title': row['title'], 'features': {key: int(row[key]) for key in data.features}}


def validate_features(values):
    data = dataset()
    if not isinstance(values, dict) or set(values) != set(data.features):
        raise InputError('Provide exactly the 32 original features. Title and Target are not prediction inputs.')
    invalid = [key for key in data.features if type(values[key]) is not int or values[key] not in (0, 1)]
    if invalid:
        raise InputError('Every feature must be an integer 0 or 1.')
    return [values[key] for key in data.features]


def model_bundle():
    global _MODEL
    if _MODEL is not None:
        return _MODEL
    with MODEL_LOCK:
        if _MODEL is not None:
            return _MODEL
        data = dataset()
        try:
            import pandas as pd
            from sklearn.neighbors import KNeighborsClassifier
            from sklearn.metrics import accuracy_score, confusion_matrix
            from threadpoolctl import threadpool_limits
            frame = lambda rows: pd.DataFrame([[int(row[key]) for key in data.features] for row in rows],
                                              columns=list(data.features), dtype='int64')
            train_x, test_x = frame(data.train), frame(data.test)
            train_y = [int(row['Target']) for row in data.train]
            test_y = [int(row['Target']) for row in data.test]
            model = KNeighborsClassifier(n_neighbors=data.k)
            with threadpool_limits(limits=1):
                model.fit(train_x, train_y)
                predictions = model.predict(test_x)
            correct = int((predictions == test_y).sum())
            agreement = sum(int(a) == b for a, b in zip(predictions, data.original_predictions))
            report = {'correct': correct, 'test_count': len(test_y),
                      'accuracy_percent': round(float(accuracy_score(test_y, predictions)) * 100, 2),
                      'agreement_count': agreement, 'matches_original': agreement == len(test_y),
                      'confusion_matrix': confusion_matrix(test_y, predictions, labels=[1, 2, 3, 4]).tolist(),
                      'scikit_learn_version': version('scikit-learn'), 'k': data.k}
            _MODEL = (model, report)
            return _MODEL
        except Exception:
            raise ModelDataError('The prediction model could not be initialized. Please try again or contact the site owner.') from None


def predict(values, sample_index=None):
    ordered = validate_features(values)
    data = dataset()
    if sample_index is not None:
        # Validate before any model initialization.
        chosen = sample(sample_index)
    else:
        chosen = None
    model, runtime_report = model_bundle()
    import pandas as pd
    from threadpoolctl import threadpool_limits
    try:
        with PREDICT_LOCK, threadpool_limits(limits=1):
            code = int(model.predict(pd.DataFrame([ordered], columns=list(data.features), dtype='int64'))[0])
        answer = {'prediction': {'code': code, **data.names[code]}, 'k': data.k,
                  'runtime_report': runtime_report, 'sample_comparison': None}
        if chosen and chosen['features'] == values:
            actual = int(data.test[sample_index]['Target'])
            answer['sample_comparison'] = {'title': chosen['title'], 'actual': data.names[actual]['name'],
                                          'matches_actual': code == actual,
                                          'original_prediction': data.names[data.original_predictions[sample_index]]['name']}
        return answer
    except Exception:
        raise ModelDataError('The model could not produce a prediction. Please try again.') from None
