"""The web part of a model service, kept apart from the models so that it can be tested alone."""

import json
import time

from fastapi import FastAPI, Request, Response
from fastapi.concurrency import run_in_threadpool

MOST_BODY = 8 * 1024 * 1024


def create_web(name, actions):
    """Each action takes the request's JSON, and returns the kind of its answer and the answer.

    An action raises ValueError if a request can never work, so sending it again is pointless.
    """
    web = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    for path, action in actions.items():
        web.post(path)(_handler(name, action))
    return web


def _handler(name, action):
    async def handle(request: Request) -> Response:
        data = bytearray()
        async for part in request.stream():
            data += part
            if len(data) > MOST_BODY:
                return Response(status_code=413)
        started = time.monotonic()
        # Only the kind of a problem is printed, because requests hold the owner's texts.
        try:
            kind, answer = await run_in_threadpool(lambda: action(json.loads(data)))
        except (KeyError, TypeError, ValueError) as error:
            print(f"{name}: refused a request ({type(error).__name__})")
            return Response(status_code=422)
        except Exception as error:
            print(f"{name}: failed ({type(error).__name__})")
            return Response(status_code=500)
        print(f"{name}: answered in {time.monotonic() - started:.0f} seconds")
        return Response(answer, media_type=kind)

    return handle
