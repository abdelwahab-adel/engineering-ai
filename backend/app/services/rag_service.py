"""
RAG (Retrieval-Augmented Generation) service.
Handles embedding, storing, and retrieving engineering documents.
"""
import chromadb
from anthropic import AsyncAnthropic
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import HuggingFaceEmbeddings
from typing import List, Optional
import json

from app.core.config import settings


class RAGService:
    def __init__(self):
        self.client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
        self.chroma = chromadb.HttpClient(
            host=settings.CHROMA_HOST,
            port=settings.CHROMA_PORT,
        )
        self.embedder = HuggingFaceEmbeddings(
            model_name="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
        )
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=800,
            chunk_overlap=100,
            separators=["\n\n", "\n", ".", " "],
        )

    def _collection(self, project_id: str):
        return self.chroma.get_or_create_collection(
            name=f"project_{project_id}",
            metadata={"hnsw:space": "cosine"},
        )

    async def index_document(
        self,
        project_id: str,
        doc_id: str,
        text: str,
        metadata: dict,
    ) -> int:
        """Split text into chunks and store embeddings in ChromaDB."""
        chunks = self.splitter.split_text(text)
        if not chunks:
            return 0

        embeddings = self.embedder.embed_documents(chunks)
        collection = self._collection(project_id)

        collection.add(
            ids=[f"{doc_id}_chunk_{i}" for i in range(len(chunks))],
            embeddings=embeddings,
            documents=chunks,
            metadatas=[{**metadata, "chunk_index": i} for i in range(len(chunks))],
        )
        return len(chunks)

    async def retrieve(
        self,
        project_id: str,
        query: str,
        n_results: int = 5,
    ) -> List[dict]:
        """Find the most relevant chunks for a query."""
        query_embedding = self.embedder.embed_query(query)
        collection = self._collection(project_id)

        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results,
        )

        chunks = []
        if results["documents"]:
            for doc, meta, dist in zip(
                results["documents"][0],
                results["metadatas"][0],
                results["distances"][0],
            ):
                chunks.append({
                    "text": doc,
                    "metadata": meta,
                    "relevance": round(1 - dist, 3),
                })
        return chunks

    async def delete_document(self, project_id: str, doc_id: str):
        collection = self._collection(project_id)
        existing = collection.get(where={"doc_id": doc_id})
        if existing["ids"]:
            collection.delete(ids=existing["ids"])


rag_service = RAGService()
