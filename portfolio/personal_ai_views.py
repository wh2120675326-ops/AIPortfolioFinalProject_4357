"""Same-origin API used by both Personal AI interfaces."""
import json
import time

from django.core.exceptions import RequestDataTooBig
from django.http import JsonResponse, StreamingHttpResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from . import personal_ai_service as chat


def fail(error):
    response = JsonResponse({"error": str(error)}, status=error.status)
    if error.retry_after:
        response["Retry-After"] = str(error.retry_after)
    return response


@never_cache
@ensure_csrf_cookie
@require_GET
def state(request):
    try:
        _, conversation = chat.get_state(request)
        return JsonResponse(chat.snapshot(conversation))
    except chat.ChatError as error:
        return fail(error)


def payload(request, fields):
    if request.content_type != "application/json":
        raise chat.ChatError("Send an application/json request.", 415)
    try:
        if len(request.body) > 12000:
            raise ValueError
        data = json.loads(request.body)
        if not isinstance(data, dict) or set(data) != set(fields):
            raise ValueError
        return data
    except (ValueError, UnicodeError, RecursionError, RequestDataTooBig):
        raise chat.ChatError("Send valid JSON within the request size limit.")


@never_cache
@csrf_protect
@require_POST
def send(request):
    try:
        data = payload(request, {"message", "request_id"})
        sid, conversation = chat.get_state(request)
        # Do not trust arbitrary client-supplied X-Forwarded-For headers.
        task = chat.submit(sid, conversation, data["message"], data["request_id"], request.META.get("REMOTE_ADDR", "unknown"))
    except chat.ChatError as error:
        return fail(error)

    def events():
        version = -1
        while True:
            value = chat.snapshot(conversation)
            if value["version"] != version:
                version = value["version"]
                yield "data: " + json.dumps(value, ensure_ascii=False) + "\n\n"
            with chat.LOCK:
                done = conversation.task is not task
            if done:
                # Ensure final state is sent even if it changed during snapshot.
                yield "data: " + json.dumps(chat.snapshot(conversation), ensure_ascii=False) + "\n\n"
                break
            time.sleep(0.08)

    response = StreamingHttpResponse(events(), content_type="text/event-stream; charset=utf-8")
    response["X-Accel-Buffering"] = "no"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@never_cache
@csrf_protect
@require_POST
def new_chat(request):
    try:
        payload(request, set())
        sid, conversation = chat.get_state(request)
        chat.reset(sid, conversation)
        return JsonResponse(chat.snapshot(conversation))
    except chat.ChatError as error:
        return fail(error)
