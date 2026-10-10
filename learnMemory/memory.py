import chromadb
from datetime import datetime


class Memory:
    def __init__(self, dbpath="./tutorial"):
        self.scratchpad = {}

        self.chroma_client = chromadb.PersistentClient(path=dbpath)
        self.collection = self.chroma_client.get_or_create_collection(
            name="long_term_memory",
            metadata={"hnsw:space": "cosine"}
        )


    def update_scratchpad(self, key: str, value: str):
        self.scratchpad[key] = value

    def get_scratchpad(self, key: str):
        return self.scratchpad.get(key, "No key found")


    def save_long_term(self, key: str, value: str):
        """Upsert a fact into ChromaDB. Same key = overwrite."""
        self.collection.upsert(
            ids=[key],
            documents=[f"{key}: {value}"],
            metadatas=[{
                "key": key,
                "value": value,
                "timestamp": datetime.now().isoformat()
            }]
        )

    def search_long_term(self, query: str, n_results: int = 3) -> list[str]:
        """Retrieve top-N semantically relevant memories for a query."""
        count = self.collection.count()
        if count == 0:
            return []
        results = self.collection.query(
            query_texts=[query],
            n_results=min(n_results, count)
        )
        return results["documents"][0] if results["documents"] else []

    def sync_scratchpad_to_long_term(self):
        """Persist every scratchpad entry into ChromaDB (called on exit)."""
        for key, value in self.scratchpad.items():
            self.save_long_term(key, str(value))
