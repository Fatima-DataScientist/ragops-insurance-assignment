from qdrant_client import QdrantClient

try:
    client = QdrantClient(
        url="http://localhost:6333",
        timeout=10
    )

    collections = client.get_collections()

    print("Successfully connected to Qdrant!")
    print("Available collections:", collections)

except Exception as error:
    print("Qdrant connection failed:")
    print(error)