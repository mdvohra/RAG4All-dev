import uuid

from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.embeddings.factory import get_embedding_provider_for_tenant
from app.database import async_session
from app.models import Chunk, Collection, Document, DocumentStatus, Tenant
from app.parsers import load_documents
from app.services.storage import get_minio_client


CHUNK_SIZE = 1000
CHUNK_OVERLAP = 150

splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    add_start_index=True,
)


async def process_document(document_id: str) -> None:
    async with async_session() as db:
        doc = await db.get(Document, uuid.UUID(document_id))
        if not doc:
            return

        doc.status = DocumentStatus.processing
        await db.commit()

        try:
            client = get_minio_client()
            response = client.get_object(settings.minio_bucket, doc.minio_path)
            data = response.read()
            response.close()
            response.release_conn()

            tenant_result = await db.execute(
                select(Tenant)
                .join(Collection, Collection.tenant_id == Tenant.id)
                .where(Collection.id == doc.collection_id)
            )
            tenant = tenant_result.scalar_one()
            embedder = get_embedding_provider_for_tenant(tenant)

            docs = load_documents(doc.filename, data)
            splits = splitter.split_documents(docs)

            await db.execute(delete(Chunk).where(Chunk.document_id == doc.id))

            for i in range(0, len(splits), 10):
                batch = splits[i : i + 10]
                vectors = await embedder.embed([s.page_content for s in batch])
                for j, (split_doc, vector) in enumerate(zip(batch, vectors)):
                    chunk = Chunk(
                        document_id=doc.id,
                        content=split_doc.page_content,
                        chunk_index=i + j,
                        metadata_={
                            **doc.metadata_,
                            **split_doc.metadata,
                            "filename": doc.filename,
                        },
                        embedding=vector,
                    )
                    db.add(chunk)

            doc.status = DocumentStatus.ready
            doc.error_message = None
            await db.commit()
        except Exception as e:
            doc.status = DocumentStatus.failed
            doc.error_message = str(e)
            await db.commit()


async def enqueue_document(ctx: dict, document_id: str) -> None:
    await process_document(document_id)
