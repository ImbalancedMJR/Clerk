"""
Embeddings — Local Vector Generation

This module generates embeddings (vector representations) of text
using a small local model. These embeddings power semantic search
in the file index.

For now, this is a stub. When implemented, it will:
1. Use Ollama's embedding API (nomic-embed-text) or
2. Use sentence-transformers Python library

Both options run entirely locally — no API calls needed.

How embeddings work:
- Text goes in → fixed-size vector of numbers comes out
- Similar text → similar vectors
- We store these vectors in ChromaDB
- When searching, we embed the query and find nearest vectors
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


class EmbeddingGenerator:
    """
    Generates embeddings for text using a local model.
    
    This is the component that makes semantic search possible.
    Without embeddings, we'd be limited to keyword matching.
    
    Parameters
    ----------
    config : dict
        The [embeddings] section from models.toml
    """

    def __init__(self, config: dict):
        self.config = config
        self.model = config.get("model", "nomic-embed-text")
        self.dimensions = config.get("dimensions", 768)
        self.provider = config.get("provider", "ollama")

        logger.info(
            f"Embedding generator initialized: {self.provider}/{self.model} "
            f"({self.dimensions} dimensions)"
        )

    async def embed(self, text: str) -> list[float]:
        """
        Generate an embedding vector for the given text.
        
        Parameters
        ----------
        text : str
            The text to embed
            
        Returns
        -------
        list[float]
            A vector of self.dimensions floats
        """
        if self.provider == "ollama":
            return await self._embed_ollama(text)
        else:
            raise ValueError(f"Unknown embedding provider: {self.provider}")

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """
        Generate embeddings for multiple texts.
        
        More efficient than calling embed() in a loop because
        some providers can batch requests.
        
        Parameters
        ----------
        texts : list[str]
            Texts to embed
            
        Returns
        -------
        list[list[float]]
            One embedding vector per input text
        """
        # TODO: Implement batching for efficiency
        results = []
        for text in texts:
            embedding = await self.embed(text)
            results.append(embedding)
        return results

    async def _embed_ollama(self, text: str) -> list[float]:
        """
        Generate embedding using Ollama's /api/embeddings endpoint.
        
        Ollama must be running and the embedding model must be pulled:
            ollama pull nomic-embed-text
        """
        import httpx

        base_url = self.config.get("base_url", "http://localhost:11434")

        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                f"{base_url}/api/embeddings",
                json={
                    "model": self.model,
                    "prompt": text,
                },
            )
            response.raise_for_status()
            data = response.json()

        return data.get("embedding", [])
