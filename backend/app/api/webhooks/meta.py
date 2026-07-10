import asyncio

import json

import logging



from fastapi import APIRouter, Depends, Request

from fastapi.responses import PlainTextResponse, Response

from sqlalchemy.ext.asyncio import AsyncSession



from app.core.meta.webhook_auth import verify_webhook_signature, webhook_verify_token_matches

from app.database import async_session, get_db

from app.services.meta_channel_service import MetaChannelService



logger = logging.getLogger(__name__)



router = APIRouter(prefix="/webhooks", tags=["webhooks"])





@router.get("/meta")

async def meta_webhook_verify(

    request: Request,

    db: AsyncSession = Depends(get_db),

):

    mode = request.query_params.get("hub.mode")

    token = request.query_params.get("hub.verify_token")

    challenge = request.query_params.get("hub.challenge")

    if mode == "subscribe" and challenge and await webhook_verify_token_matches(db, token):

        return PlainTextResponse(content=str(challenge))

    return Response(status_code=403)





async def _process_webhook(body: dict) -> None:

    async with async_session() as db:

        try:

            service = MetaChannelService(db)

            await service.process_webhook_payload(body)

        except Exception:

            logger.exception("Meta webhook processing failed")

            await db.rollback()





@router.post("/meta")

async def meta_webhook_events(request: Request, db: AsyncSession = Depends(get_db)):

    raw_body = await request.body()

    signature = request.headers.get("x-hub-signature-256")

    if not await verify_webhook_signature(db, raw_body, signature):

        return Response(status_code=401)



    try:

        body = json.loads(raw_body.decode("utf-8"))

    except json.JSONDecodeError:

        return Response(status_code=400)



    asyncio.create_task(_process_webhook(body))

    return Response(status_code=200)

