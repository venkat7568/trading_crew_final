#project\tools\graph_vectordb_toolkit.py
#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import json
import gzip
from typing import List, Dict, Optional, Tuple, Set, Any
from collections import defaultdict
import numpy as np
import hnswlib
from sentence_transformers import SentenceTransformer


# ========================================
# UTILITY FUNCTIONS
# ========================================

def is_gzip(path: str) -> bool:
    """Check if file is gzipped."""
    return path.endswith(".gz")

def open_any(path: str, mode: str = "r"):
    """Open regular or gzipped file."""
    if "r" in mode:
        return gzip.open(path, "rt", encoding="utf-8") if is_gzip(path) else open(path, "r", encoding="utf-8")
    elif "w" in mode:
        return gzip.open(path, "wt", encoding="utf-8") if is_gzip(path) else open(path, "w", encoding="utf-8")
    return open(path, mode, encoding="utf-8")


# ========================================
# GRAPH DATABASE TOOLS
# ========================================

class GraphDB:
    """Interface to the event graph database."""
    
    def __init__(self, graph_dir: str = "graph"):
        """
        Initialize the graph database.
        
        Args:
            graph_dir: Directory containing graph files
        """
        self.graph_dir = graph_dir
        self.events_path = os.path.join(graph_dir, "combined_events.jsonl")
        self.edges_path = os.path.join(graph_dir, "detective_edges_scored.jsonl")
        
        # Lazy loading
        self._events_cache: Optional[Dict[str, Dict]] = None
        self._edges_cache: Optional[List[Dict]] = None
        self._adjacency_list: Optional[Dict[str, List[Dict]]] = None
    
    def _load_events(self) -> Dict[str, Dict]:
        """Load all events into memory, indexed by event_id."""
        if self._events_cache is not None:
            return self._events_cache
        
        events = {}
        skipped = 0
        with open_any(self.events_path) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    event = json.loads(line)
                    # Skip events without event_id
                    if "event_id" not in event:
                        skipped += 1
                        continue
                    events[event["event_id"]] = event
                except (json.JSONDecodeError, KeyError) as e:
                    skipped += 1
                    continue
        
        self._events_cache = events
        print(f"Loaded {len(events)} events (skipped {skipped} invalid entries)")
        return events
    
    def _load_edges(self) -> List[Dict]:
        """Load all edges."""
        if self._edges_cache is not None:
            return self._edges_cache
        
        edges = []
        with open_any(self.edges_path) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                edge = json.loads(line)
                edges.append(edge)
        
        self._edges_cache = edges
        print(f"Loaded {len(edges)} edges")
        return edges
    
    def _build_adjacency_list(self) -> Dict[str, List[Dict]]:
        """Build adjacency list for fast graph traversal."""
        if self._adjacency_list is not None:
            return self._adjacency_list
        
        edges = self._load_edges()
        adj_list = defaultdict(list)
        
        for edge in edges:
            from_id = edge["from"]
            to_id = edge["to"]
            
            # Add edge from -> to
            adj_list[from_id].append({
                "event_id": to_id,
                "relation": edge.get("relation_primary"),
                "subtype": edge.get("relation_subtype"),
                "score": edge.get("score", 0.0),
                "directed": edge.get("directed", False),
                "notes": edge.get("notes"),
                "components": edge.get("components", {})
            })
            
            # If undirected, add reverse edge
            if not edge.get("directed", False):
                adj_list[to_id].append({
                    "event_id": from_id,
                    "relation": edge.get("relation_primary"),
                    "subtype": edge.get("relation_subtype"),
                    "score": edge.get("score", 0.0),
                    "directed": False,
                    "notes": edge.get("notes"),
                    "components": edge.get("components", {})
                })
        
        self._adjacency_list = dict(adj_list)
        return self._adjacency_list
    
    # ========================================
    # EVENT RETRIEVAL TOOLS
    # ========================================
    
    def get_event_by_id(self, event_id: str) -> Optional[Dict]:
        """
        Retrieve a single event by its ID.
        
        Args:
            event_id: The event ID to retrieve
            
        Returns:
            Event dictionary or None if not found
        """
        events = self._load_events()
        return events.get(event_id)
    
    def get_events_by_ids(self, event_ids: List[str]) -> List[Dict]:
        """
        Retrieve multiple events by their IDs.
        
        Args:
            event_ids: List of event IDs
            
        Returns:
            List of event dictionaries
        """
        events = self._load_events()
        return [events[eid] for eid in event_ids if eid in events]
    
    def search_events(
        self,
        domain: Optional[str] = None,
        event_type: Optional[str] = None,
        actor_name: Optional[str] = None,
        location: Optional[Dict[str, str]] = None,
        time_range: Optional[Tuple[str, str]] = None,
        min_confidence: Optional[float] = None,
        limit: int = 100
    ) -> List[Dict]:
        """
        Search events by various filters.
        
        Args:
            domain: Filter by domain (e.g., "technology", "politics")
            event_type: Filter by event type
            actor_name: Filter by actor name (case-insensitive partial match)
            location: Filter by location dict, e.g., {"country": "India"}
            time_range: Tuple of (start_date, end_date) in ISO format
            min_confidence: Minimum extraction confidence
            limit: Maximum number of results
            
        Returns:
            List of matching events
        """
        events = self._load_events()
        results = []
        
        for event in events.values():
            # Domain filter
            if domain and event.get("domain") != domain:
                continue
            
            # Type filter
            if event_type and event.get("type") != event_type:
                continue
            
            # Actor filter
            if actor_name:
                actors = event.get("actors", [])
                actor_names = [a.get("canonical_name", "").lower() for a in actors]
                if not any(actor_name.lower() in name for name in actor_names):
                    continue
            
            # Location filter
            if location:
                place = event.get("place", {})
                match = all(place.get(k) == v for k, v in location.items())
                if not match:
                    continue
            
            # Time range filter
            if time_range:
                start_filter, end_filter = time_range
                event_time = event.get("time", {}).get("start")
                if not event_time:
                    continue
                if event_time < start_filter or event_time > end_filter:
                    continue
            
            # Confidence filter
            if min_confidence:
                confidence = event.get("extraction_confidence", 0.0)
                if confidence < min_confidence:
                    continue
            
            results.append(event)
            
            if len(results) >= limit:
                break
        
        return results
    
    # ========================================
    # EDGE/RELATIONSHIP TOOLS
    # ========================================
    
    def get_edges_for_event(self, event_id: str) -> List[Dict]:
        """
        Get all edges connected to a specific event.
        
        Args:
            event_id: The event ID
            
        Returns:
            List of edge dictionaries with neighbor info
        """
        adj_list = self._build_adjacency_list()
        return adj_list.get(event_id, [])
    
    def get_related_events(
        self,
        event_id: str,
        relation_type: Optional[str] = None,
        min_score: float = 0.0,
        max_hops: int = 1
    ) -> List[Dict]:
        """
        Get events related to a given event via graph traversal.
        
        Args:
            event_id: Starting event ID
            relation_type: Filter by relation type (e.g., "causal", "temporal")
            min_score: Minimum edge score threshold
            max_hops: Maximum number of hops (1 = direct neighbors only)
            
        Returns:
            List of related event dictionaries with relationship metadata
        """
        adj_list = self._build_adjacency_list()
        events = self._load_events()
        
        visited = set()
        results = []
        queue = [(event_id, 0)]  # (event_id, current_hop)
        
        while queue:
            current_id, hop = queue.pop(0)
            
            if current_id in visited or hop > max_hops:
                continue
            
            visited.add(current_id)
            
            # Get neighbors
            neighbors = adj_list.get(current_id, [])
            
            for neighbor_info in neighbors:
                neighbor_id = neighbor_info["event_id"]
                
                # Apply filters
                if relation_type and neighbor_info.get("relation") != relation_type:
                    continue
                
                if neighbor_info.get("score", 0.0) < min_score:
                    continue
                
                # Add to results if within hops and not the starting event
                if hop < max_hops and neighbor_id != event_id:
                    event_data = events.get(neighbor_id)
                    if event_data:
                        result = {
                            **event_data,
                            "_relationship": {
                                "hops": hop + 1,
                                "relation": neighbor_info.get("relation"),
                                "subtype": neighbor_info.get("relation_subtype"),
                                "score": neighbor_info.get("score"),
                                "notes": neighbor_info.get("notes")
                            }
                        }
                        results.append(result)
                
                # Add to queue for further exploration
                if hop + 1 < max_hops:
                    queue.append((neighbor_id, hop + 1))
        
        return results
    
    def get_event_cluster(self, event_id: str, min_score: float = 0.3) -> List[Dict]:
        """
        Get tightly connected cluster of events around a given event.
        
        Args:
            event_id: Center event ID
            min_score: Minimum edge score for inclusion
            
        Returns:
            List of events in the cluster
        """
        return self.get_related_events(
            event_id=event_id,
            min_score=min_score,
            max_hops=2
        )


# ========================================
# VECTOR DATABASE TOOLS
# ========================================

class VectorDB:
    """Interface to the HNSW vector database."""
    
    def __init__(
        self,
        vectordb_dir: str = "vectordb_nomic",
        model_name: str = "nomic-ai/nomic-embed-text-v1.5",
        device: Optional[str] = None
    ):
        """
        Initialize the vector database.
        
        Args:
            vectordb_dir: Directory containing vector DB files
            model_name: SentenceTransformer model name for encoding queries
            device: Device for model ('cuda' or 'cpu')
        """
        self.vectordb_dir = vectordb_dir
        self.model_name = model_name
        
        # Load model
        if device is None:
            device = "cuda" if self._torch_cuda_available() else "cpu"
        self.device = device
        
        try:
            self.model = SentenceTransformer(model_name, device=device, trust_remote_code=True)
        except TypeError:
            self.model = SentenceTransformer(
                model_name,
                device=device,
                model_kwargs={"trust_remote_code": True}
            )
        
        # Load indices and metadata
        self.indices = {}
        self.metadata = {}
        self.stats = {}
        
        self._load_collections()
    
    def _torch_cuda_available(self) -> bool:
        """Check if CUDA is available."""
        try:
            import torch
            return torch.cuda.is_available()
        except Exception:
            return False
    
    def _load_collections(self):
        """Load all available collections (primary and micro)."""
        for collection_name in ["primary", "micro"]:
            stats_path = os.path.join(self.vectordb_dir, f"{collection_name}.stats.json")
            
            if not os.path.exists(stats_path):
                print(f"Warning: {collection_name} collection not found")
                continue
            
            # Load stats
            with open(stats_path, "r", encoding="utf-8") as f:
                stats = json.load(f)
            self.stats[collection_name] = stats
            
            # Load HNSW index
            index = hnswlib.Index(space=stats["space"], dim=stats["dim"])
            index.load_index(stats["index_path"])
            index.set_ef(stats["ef_search"])
            self.indices[collection_name] = index
            
            # Load metadata
            meta = {}
            with open(stats["meta_path"], "r", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    rec = json.loads(line)
                    meta[int(rec["label"])] = rec
            self.metadata[collection_name] = meta
            
            print(f"Loaded {collection_name}: {stats['vectors']} vectors, dim={stats['dim']}")
    
    # ========================================
    # SEMANTIC SEARCH TOOLS
    # ========================================
    
    def search(
        self,
        query: str,
        collection: str = "micro",
        k: int = 10,
        min_similarity: float = 0.0,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Dict]:
        """
        Semantic search in the vector database.
        
        Args:
            query: Search query text
            collection: Which collection to search ("primary" or "micro")
            k: Number of results to return
            min_similarity: Minimum similarity threshold (0-1)
            filters: Optional metadata filters, e.g., {"domain": "technology"}
            
        Returns:
            List of search results with metadata and similarity scores
        """
        if collection not in self.indices:
            raise ValueError(f"Collection '{collection}' not loaded")
        
        # Encode query
        q_vec = self.model.encode([query], normalize_embeddings=True, convert_to_numpy=True)
        
        # Search
        index = self.indices[collection]
        labels, distances = index.knn_query(q_vec, k=k * 10)  # Get more for filtering
        
        # Process results
        results = []
        space = self.stats[collection]["space"]
        
        for label, dist in zip(labels[0], distances[0]):
            # Convert distance to similarity
            similarity = 1.0 - float(dist) if space == "cosine" else -float(dist)
            
            # Check similarity threshold
            if similarity < min_similarity:
                continue
            
            # Get metadata
            meta = self.metadata[collection].get(int(label), {})
            
            # Apply filters
            if filters:
                match = all(meta.get(k) == v for k, v in filters.items())
                if not match:
                    continue
            
            result = {
                **meta,
                "_similarity": similarity,
                "_distance": float(dist),
                "_collection": collection
            }
            results.append(result)
            
            if len(results) >= k:
                break
        
        return results
    
    def multi_query_search(
        self,
        queries: List[str],
        collection: str = "micro",
        k_per_query: int = 5,
        min_similarity: float = 0.0
    ) -> List[Dict]:
        """
        Search with multiple queries and merge results.
        
        Args:
            queries: List of query strings
            collection: Which collection to search
            k_per_query: Results per query
            min_similarity: Minimum similarity threshold
            
        Returns:
            Deduplicated and ranked search results
        """
        all_results = {}
        
        for query in queries:
            results = self.search(
                query=query,
                collection=collection,
                k=k_per_query,
                min_similarity=min_similarity
            )
            
            for result in results:
                chunk_id = result.get("chunk_id")
                if chunk_id not in all_results or result["_similarity"] > all_results[chunk_id]["_similarity"]:
                    all_results[chunk_id] = result
        
        # Sort by similarity
        sorted_results = sorted(
            all_results.values(),
            key=lambda x: x["_similarity"],
            reverse=True
        )
        
        return sorted_results
    
    def get_chunk_by_id(self, chunk_id: str, collection: str = "micro") -> Optional[Dict]:
        """
        Retrieve a specific chunk by its ID.
        
        Args:
            chunk_id: The chunk ID to retrieve
            collection: Which collection to search
            
        Returns:
            Chunk metadata or None if not found
        """
        if collection not in self.metadata:
            return None
        
        for meta in self.metadata[collection].values():
            if meta.get("chunk_id") == chunk_id or meta.get("micro_chunk_id") == chunk_id:
                return meta
        
        return None


# ========================================
# HYBRID GRAPH + VECTOR TOOLS
# ========================================

class HybridKnowledgeBase:
    """Combined graph and vector database for comprehensive retrieval."""
    
    def __init__(
        self,
        graph_dir: str = "graph",
        vectordb_dir: str = "vectordb_nomic",
        model_name: str = "nomic-ai/nomic-embed-text-v1.5"
    ):
        """Initialize hybrid knowledge base."""
        self.graph_db = GraphDB(graph_dir)
        self.vector_db = VectorDB(vectordb_dir, model_name)
    
    def search_with_context(
        self,
        query: str,
        k_semantic: int = 10,
        k_graph: int = 5,
        collection: str = "micro",
        min_similarity: float = 0.3,
        graph_hops: int = 1
    ) -> Dict[str, List[Dict]]:
        """
        Hybrid search: semantic search + graph context.
        
        Args:
            query: Search query
            k_semantic: Number of semantic search results
            k_graph: Number of related events per result
            collection: Vector collection to search
            min_similarity: Minimum similarity for semantic search
            graph_hops: Graph traversal depth
            
        Returns:
            Dictionary with 'chunks' and 'events' keys
        """
        # Semantic search
        chunks = self.vector_db.search(
            query=query,
            collection=collection,
            k=k_semantic,
            min_similarity=min_similarity
        )
        
        # Extract doc_ids from chunks
        doc_ids = set(chunk.get("doc_id") for chunk in chunks if chunk.get("doc_id"))
        
        # Find events from these documents
        events_map = {}
        all_events = self.graph_db._load_events()
        
        for event_id, event in all_events.items():
            if event.get("doc_id") in doc_ids:
                events_map[event_id] = event
                
                # Get related events via graph
                if graph_hops > 0:
                    related = self.graph_db.get_related_events(
                        event_id=event_id,
                        max_hops=graph_hops
                    )
                    for rel_event in related[:k_graph]:
                        events_map[rel_event["event_id"]] = rel_event
        
        return {
            "chunks": chunks,
            "events": list(events_map.values())
        }
    
    def expand_event_with_evidence(self, event_id: str) -> Dict:
        """
        Get event with full text evidence from vector DB.
        
        Args:
            event_id: Event ID to expand
            
        Returns:
            Event with expanded evidence chunks
        """
        event = self.graph_db.get_event_by_id(event_id)
        if not event:
            return {}
        
        # Get evidence chunks
        evidence = event.get("evidence", [])
        expanded_evidence = []
        
        for ev in evidence:
            micro_chunk_id = ev.get("micro_chunk_id")
            if micro_chunk_id:
                chunk = self.vector_db.get_chunk_by_id(micro_chunk_id, collection="micro")
                if chunk:
                    expanded_evidence.append({
                        **ev,
                        "_chunk_metadata": chunk
                    })
        
        return {
            **event,
            "evidence": expanded_evidence
        }


# ========================================
# EXAMPLE USAGE & TESTS
# ========================================

def example_usage():
    """Demonstrate the toolkit."""
    
    # Initialize
    print("=== Initializing Knowledge Base ===")
    kb = HybridKnowledgeBase()
    
    print("\n=== Example 1: Search Events by Domain ===")
    tech_events = kb.graph_db.search_events(domain="technology", limit=5)
    for event in tech_events:
        print(f"- {event['event_id']}: {event['summary']}")
    
    print("\n=== Example 2: Semantic Search ===")
    results = kb.vector_db.search(
        query="artificial intelligence and chips",
        collection="micro",
        k=5,
        min_similarity=0.3
    )
    for i, result in enumerate(results, 1):
        print(f"{i}. Similarity: {result['_similarity']:.3f}")
        print(f"   Doc: {result.get('doc_id', 'N/A')}")
        print(f"   Domain: {result.get('domain', 'N/A')}")
    
    print("\n=== Example 3: Hybrid Search ===")
    hybrid_results = kb.search_with_context(
        query="Modi and semiconductor",
        k_semantic=3,
        k_graph=2,
        min_similarity=0.3
    )
    print(f"Found {len(hybrid_results['chunks'])} chunks and {len(hybrid_results['events'])} events")
    
    print("\n=== Example 4: Graph Traversal ===")
    if tech_events:
        event_id = tech_events[0]['event_id']
        related = kb.graph_db.get_related_events(event_id, max_hops=1)
        print(f"Event {event_id} has {len(related)} related events")


if __name__ == "__main__":
    example_usage()