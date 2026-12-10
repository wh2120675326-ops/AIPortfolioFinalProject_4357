"""Public ML endpoints: fixed local artifacts, no uploads or external APIs."""
import json
from pathlib import Path

from django.http import FileResponse, JsonResponse, Http404
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST
from django.core.exceptions import RequestDataTooBig

from . import ml_service as ml


def page_context():
    try:
        data = ml.dataset()
        return {'ml_report': data.original_report, 'ml_k': data.k, 'ml_features': ml.feature_schema(),
                'ml_samples': [{'index': i, 'title': row['title']} for i, row in enumerate(data.test)],
                'ml_error': ''}
    except ml.ModelDataError:
        return {'ml_error': 'The original analysis is temporarily unavailable. Please contact the site owner.'}


@never_cache
@ensure_csrf_cookie
@require_GET
def sample_api(request):
    try:
        raw = request.GET.get('index', '')
        if not raw.isascii() or not raw.isdecimal() or len(raw) > 4:
            raise ml.InputError('Choose a valid original test example.')
        return JsonResponse(ml.sample(int(raw)))
    except ml.InputError as exc:
        return JsonResponse({'error': str(exc)}, status=400)
    except ml.ModelDataError:
        return JsonResponse({'error': 'Original test examples are temporarily unavailable.'}, status=503)


@never_cache
@csrf_protect
@require_POST
def predict_api(request):
    try:
        if len(request.body) > 10000:
            raise ValueError
        body = json.loads(request.body)
        if not isinstance(body, dict) or not set(body).issubset({'features', 'sample_index'}):
            raise ValueError
    except (ValueError, UnicodeError, RecursionError, RequestDataTooBig):
        return JsonResponse({'error': 'Send a valid prediction request within the size limit.'}, status=400)
    try:
        return JsonResponse(ml.predict(body.get('features'), body.get('sample_index')))
    except ml.InputError as exc:
        return JsonResponse({'error': str(exc)}, status=400)
    except ml.ModelDataError:
        return JsonResponse({'error': 'Prediction is temporarily unavailable. Please try again or contact the site owner.'}, status=503)


@require_GET
def original_predictions(request):
    path = ml.ROOT / 'outputs' / 'game_ratings_predictions.xlsx'
    if not path.is_file():
        raise Http404
    return FileResponse(path.open('rb'), as_attachment=True, filename='game_ratings_predictions-original.xlsx',
                        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
