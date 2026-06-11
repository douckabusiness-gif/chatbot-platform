"""RAG Service: vector search + LLM generation"""
import hashlib
from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct, VectorParams, Distance, Filter, FieldCondition, MatchValue
from app.core.config import get_settings
from app.services.llm_provider import get_llm_provider

settings = get_settings()
llm = get_llm_provider()
qdrant = QdrantClient(url=settings.QDRANT_URL)


async def ensure_collection(org_id: str, language: str = "fr"):
    """Create a Qdrant collection per org + language if not exists."""
    collection_name = f"kb_{org_id}_{language}"
    collections = [c.name for c in qdrant.get_collections().collections]
    if collection_name not in collections:
        qdrant.create_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(
                size=settings.QDRANT_VECTOR_SIZE,
                distance=Distance.COSINE,
            ),
        )
    return collection_name


async def embed_text(text: str) -> list[float]:
    """Get embedding vector for a text."""
    embeddings = await llm.embed([text])
    return embeddings[0]


async def embed_texts(texts: list[str]) -> list[list[float]]:
    """Batch embedding."""
    return await llm.embed(texts)


async def index_chunks(org_id: str, doc_id: str, chunks: list[str], language: str = "fr"):
    """Index document chunks into Qdrant."""
    collection = await ensure_collection(org_id, language)
    vectors = await embed_texts(chunks)

    points = []
    for i, (chunk, vector) in enumerate(zip(chunks, vectors)):
        point_id = hashlib.md5(f"{doc_id}_{i}".encode()).hexdigest()
        points.append(PointStruct(
            id=point_id,
            vector=vector,
            payload={
                "doc_id": doc_id,
                "org_id": org_id,
                "language": language,
                "chunk_index": i,
                "text": chunk,
            },
        ))

    # Insert in batches of 100
    for i in range(0, len(points), 100):
        batch = points[i:i + 100]
        qdrant.upsert(collection_name=collection, points=batch)

    return len(points)


async def search_knowledge(
    org_id: str,
    query: str,
    language: str = "fr",
    top_k: int = 5,
    department_id: str | None = None,
) -> list[dict]:
    """Search the knowledge base for relevant chunks."""
    collection = f"kb_{org_id}_{language}"
    collections = [c.name for c in qdrant.get_collections().collections]

    if collection not in collections:
        # Try fallback to default language
        collection = f"kb_{org_id}_fr"
        if collection not in collections:
            return []

    query_vector = await embed_text(query)

    results = qdrant.search(
        collection_name=collection,
        query_vector=query_vector,
        limit=top_k,
    )

    return [
        {
            "text": r.payload["text"],
            "doc_id": r.payload.get("doc_id", ""),
            "score": r.score,
        }
        for r in results
    ]


async def generate_answer(query: str, sources: list[dict], language: str = "fr") -> str:
    """Generate an answer using the LLM, grounded in retrieved sources."""
    if not sources:
        return "Je n'ai pas trouvé d'information pertinente dans la base de connaissances. Un agent humain va prendre le relais."

    context = "\n\n---\n\n".join([s["text"] for s in sources])

    system_prompt = f"""Tu es un assistant de support client professionnel et utile. Réponds en {language}.

RÈGLES:
1. Réponds UNIQUEMENT à partir du contexte fourni ci-dessous.
2. Si le contexte ne contient pas la réponse, dis-le honnêtement.
3. Sois concis, clair, et poli.
4. Cite les sources quand c'est pertinent.
5. Si la question nécessite une action humaine (remboursement, accès compte), propose de transférer à un agent.

CONTEXTE:
{context}"""

    response = await llm.generate(
        system_prompt=system_prompt,
        user_message=query,
        max_tokens=1024,
        temperature=0.3,
    )

    return response
