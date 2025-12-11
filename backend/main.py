from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import pickle
import sqlite3
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
import networkx as nx
import tempfile
import os
import sys

sys.path.append('..')

from audio_fingerprinting import AudioFingerprinter, FingerprintDatabase

app = FastAPI(title="EchoPrint Recommendation API")

# Enable CORS for Streamlit
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global variables for loaded models
recommendation_data = None
graph = None
db_conn = None
audio_fingerprinter = None
fingerprint_db = None

# ============================================================================
# Load Models on Startup
# ============================================================================

@app.on_event("startup")
async def load_models():
    global recommendation_data, graph, db_conn, audio_fingerprinter, fingerprint_db
    
    # Use absolute paths for your system
    base_path = "../data"
    
    print("Loading recommendation model...")
    with open(f'{base_path}/recommendation_model.pkl', 'rb') as f:
        recommendation_data = pickle.load(f)
    
    print("Loading track similarity graph...")
    with open(f'{base_path}/track_similarity_graph.gpickle', 'rb') as f:
        graph = pickle.load(f)
    
    print("Connecting to database...")
    db_conn = sqlite3.connect(f'{base_path}/echoprint.db', check_same_thread=False)
    
    print("Loading audio fingerprinter...")
    audio_fingerprinter = AudioFingerprinter()
    
    # Check if fingerprint database exists
    fingerprint_db_path = f'{base_path}/fingerprints.db'
    if os.path.exists(fingerprint_db_path):
        print("Loading fingerprint database...")
        fingerprint_db = FingerprintDatabase(fingerprint_db_path)
        print("✓ Audio identification enabled!")
    else:
        print("⚠️  Fingerprint database not found. Audio identification disabled.")
        print("   Run: python audio_fingerprinting.py to build it.")
    
    print("✓ All models loaded successfully!")

# ============================================================================
# Request/Response Models
# ============================================================================

class TrackInfo(BaseModel):
    track_id: int
    title: str
    genre: str
    artist: str

class RecommendationRequest(BaseModel):
    track_ids: List[int]
    method: str = "hybrid"  # "graph", "embedding", or "hybrid"
    top_k: int = 10

class RecommendationResponse(BaseModel):
    recommendations: List[dict]

class SearchRequest(BaseModel):
    query: str
    limit: int = 20

class IdentificationResult(BaseModel):
    track_id: int
    title: str
    artist: str
    genre: str
    confidence: float
    match_count: int

# ============================================================================
# API Endpoints
# ============================================================================

@app.get("/")
async def root():
    return {
        "message": "EchoPrint Recommendation API",
        "version": "2.0",
        "features": {
            "recommendations": True,
            "audio_identification": fingerprint_db is not None
        },
        "endpoints": {
            "health": "/health",
            "stats": "/stats",
            "search": "/search",
            "track": "/track/{track_id}",
            "recommendations": "/recommendations",
            "random_tracks": "/random-tracks",
            "identify_audio": "/identify (POST audio file)",
            "fingerprint_status": "/fingerprint-status"
        }
    }

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "models_loaded": recommendation_data is not None,
        "graph_loaded": graph is not None,
        "database_connected": db_conn is not None,
        "audio_identification_enabled": fingerprint_db is not None
    }

@app.get("/fingerprint-status")
async def fingerprint_status():
    """Check if audio identification is available"""
    if fingerprint_db is None:
        return {
            "enabled": False,
            "message": "Fingerprint database not found. Run audio_fingerprinting.py to enable.",
            "instructions": "cd backend && python audio_fingerprinting.py"
        }
    
    # Count fingerprints
    conn = sqlite3.connect(fingerprint_db.db_path)
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(DISTINCT track_id) FROM fingerprints')
    track_count = cursor.fetchone()[0]
    cursor.execute('SELECT COUNT(*) FROM fingerprints')
    fingerprint_count = cursor.fetchone()[0]
    conn.close()
    
    return {
        "enabled": True,
        "tracks_indexed": track_count,
        "total_fingerprints": fingerprint_count,
        "avg_fingerprints_per_track": fingerprint_count // max(track_count, 1)
    }

@app.post("/identify")
async def identify_audio(file: UploadFile = File(...)):
    """
    Identify a song from uploaded audio file
    Supports: MP3, WAV, OGG, M4A, FLAC
    """
    if fingerprint_db is None:
        raise HTTPException(
            status_code=503, 
            detail="Audio identification not available. Fingerprint database not loaded."
        )
    
    # Check file type
    allowed_types = ['audio/mpeg', 'audio/wav', 'audio/ogg', 'audio/m4a', 'audio/flac', 'audio/mp3']
    if file.content_type not in allowed_types and not file.filename.endswith(('.mp3', '.wav', '.ogg', '.m4a', '.flac')):
        raise HTTPException(status_code=400, detail="Unsupported audio format")
    
    # Save uploaded file temporarily
    with tempfile.NamedTemporaryFile(delete=False, suffix='.mp3') as tmp_file:
        content = await file.read()
        tmp_file.write(content)
        tmp_path = tmp_file.name
    
    try:
        # Generate fingerprints from uploaded audio
        print(f"Processing uploaded file: {file.filename}")
        query_hashes = audio_fingerprinter.fingerprint_file(tmp_path, duration=15)
        
        if not query_hashes:
            raise HTTPException(status_code=400, detail="Could not process audio file")
        
        print(f"Generated {len(query_hashes)} fingerprints")
        
        # Match against database with lower threshold for acoustic versions
        matches = fingerprint_db.match(query_hashes, min_matches=3)
        
        if not matches:
            return {
                "identified": False,
                "message": "No matches found",
                "suggestions": "Try recording a longer clip or checking audio quality"
            }
        
        # Get top match details
        top_matches = []
        cursor = db_conn.cursor()
        
        for track_id, match_count, confidence in matches[:5]:
            cursor.execute('''
                SELECT t.title, t.genre, a.name as artist
                FROM tracks t
                JOIN artists a ON t.artist_id = a.artist_id
                WHERE t.track_id = ?
            ''', (track_id,))
            
            row = cursor.fetchone()
            if row:
                top_matches.append({
                    "track_id": track_id,
                    "title": row[0],
                    "artist": row[2],
                    "genre": row[1],
                    "confidence": round(confidence, 3),
                    "match_count": match_count
                })
        
        if top_matches:
            return {
                "identified": True,
                "best_match": top_matches[0],
                "alternative_matches": top_matches[1:] if len(top_matches) > 1 else []
            }
        else:
            return {
                "identified": False,
                "message": "Matches found but track details unavailable"
            }
    
    finally:
        # Clean up temp file
        os.unlink(tmp_path)

@app.get("/stats")
async def get_stats():
    cursor = db_conn.cursor()
    
    cursor.execute('SELECT COUNT(*) FROM tracks')
    total_tracks = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(DISTINCT genre) FROM tracks')
    total_genres = cursor.fetchone()[0]
    
    cursor.execute('SELECT genre, COUNT(*) as count FROM tracks GROUP BY genre ORDER BY count DESC LIMIT 10')
    top_genres = [{"genre": row[0], "count": row[1]} for row in cursor.fetchall()]
    
    return {
        "total_tracks": total_tracks,
        "total_genres": total_genres,
        "graph_nodes": graph.number_of_nodes(),
        "graph_edges": graph.number_of_edges(),
        "top_genres": top_genres
    }

@app.get("/search")
async def search_tracks(query: str, limit: int = 20):
    cursor = db_conn.cursor()
    
    cursor.execute('''
        SELECT t.track_id, t.title, t.genre, a.name as artist
        FROM tracks t
        JOIN artists a ON t.artist_id = a.artist_id
        WHERE t.title LIKE ? OR a.name LIKE ? OR t.genre LIKE ?
        LIMIT ?
    ''', (f'%{query}%', f'%{query}%', f'%{query}%', limit))
    
    results = []
    for row in cursor.fetchall():
        results.append({
            "track_id": row[0],
            "title": row[1],
            "genre": row[2],
            "artist": row[3]
        })
    
    return {"results": results, "count": len(results)}

@app.get("/track/{track_id}")
async def get_track(track_id: int):
    cursor = db_conn.cursor()
    
    cursor.execute('''
        SELECT t.track_id, t.title, t.genre, a.name as artist
        FROM tracks t
        JOIN artists a ON t.artist_id = a.artist_id
        WHERE t.track_id = ?
    ''', (track_id,))
    
    row = cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Track not found")
    
    return {
        "track_id": row[0],
        "title": row[1],
        "genre": row[2],
        "artist": row[3]
    }

@app.get("/random-tracks")
async def get_random_tracks(limit: int = 10, genre: Optional[str] = None):
    cursor = db_conn.cursor()
    
    if genre:
        cursor.execute('''
            SELECT t.track_id, t.title, t.genre, a.name as artist
            FROM tracks t
            JOIN artists a ON t.artist_id = a.artist_id
            WHERE t.genre = ?
            ORDER BY RANDOM()
            LIMIT ?
        ''', (genre, limit))
    else:
        cursor.execute('''
            SELECT t.track_id, t.title, t.genre, a.name as artist
            FROM tracks t
            JOIN artists a ON t.artist_id = a.artist_id
            ORDER BY RANDOM()
            LIMIT ?
        ''', (limit,))
    
    results = []
    for row in cursor.fetchall():
        results.append({
            "track_id": row[0],
            "title": row[1],
            "genre": row[2],
            "artist": row[3]
        })
    
    return {"tracks": results}

@app.post("/recommendations")
async def get_recommendations(request: RecommendationRequest):
    track_ids = request.track_ids
    method = request.method
    top_k = request.top_k
    
    if not track_ids:
        raise HTTPException(status_code=400, detail="No track IDs provided")
    
    # Get recommendations based on method
    if method == "graph":
        recommendations = get_graph_recommendations(track_ids, top_k)
    elif method == "embedding":
        recommendations = get_embedding_recommendations(track_ids, top_k)
    else:  # hybrid
        recommendations = get_hybrid_recommendations(track_ids, top_k)
    
    return {"recommendations": recommendations, "method": method}

# ============================================================================
# Recommendation Functions
# ============================================================================

def get_graph_recommendations(seed_track_ids: List[int], top_k: int = 10):
    """Graph-based recommendations using network traversal"""
    recommendation_scores = {}
    
    for start_track in seed_track_ids:
        if start_track not in graph:
            continue
        
        neighbors = list(graph.neighbors(start_track))
        
        for neighbor in neighbors:
            if neighbor not in seed_track_ids:
                weight = graph[start_track][neighbor]['weight']
                
                if neighbor not in recommendation_scores:
                    recommendation_scores[neighbor] = 0
                recommendation_scores[neighbor] += weight
    
    # Sort and get top-k
    sorted_recs = sorted(recommendation_scores.items(), key=lambda x: x[1], reverse=True)[:top_k]
    
    # Get track details
    recommendations = []
    cursor = db_conn.cursor()
    
    for track_id, score in sorted_recs:
        cursor.execute('''
            SELECT t.title, t.genre, a.name as artist
            FROM tracks t
            JOIN artists a ON t.artist_id = a.artist_id
            WHERE t.track_id = ?
        ''', (track_id,))
        
        row = cursor.fetchone()
        if row:
            recommendations.append({
                "track_id": track_id,
                "title": row[0],
                "genre": row[1],
                "artist": row[2],
                "score": float(score)
            })
    
    return recommendations

def get_embedding_recommendations(seed_track_ids: List[int], top_k: int = 10):
    """Embedding-based recommendations using cosine similarity"""
    track_ids = recommendation_data['track_ids']
    embedding_matrix = recommendation_data['embedding_matrix']
    
    # Get embeddings for seed tracks
    seed_indices = [track_ids.index(tid) for tid in seed_track_ids if tid in track_ids]
    
    if not seed_indices:
        return []
    
    # Compute average embedding
    seed_embedding = np.mean(embedding_matrix[seed_indices], axis=0)
    
    # Find similar tracks
    similarities = cosine_similarity([seed_embedding], embedding_matrix)[0]
    
    # Get top-k (excluding seed tracks)
    recommendations = []
    sorted_indices = np.argsort(similarities)[::-1]
    
    cursor = db_conn.cursor()
    
    for idx in sorted_indices:
        track_id = track_ids[idx]
        
        if track_id not in seed_track_ids:
            cursor.execute('''
                SELECT t.title, t.genre, a.name as artist
                FROM tracks t
                JOIN artists a ON t.artist_id = a.artist_id
                WHERE t.track_id = ?
            ''', (track_id,))
            
            row = cursor.fetchone()
            if row:
                recommendations.append({
                    "track_id": track_id,
                    "title": row[0],
                    "genre": row[1],
                    "artist": row[2],
                    "score": float(similarities[idx])
                })
                
                if len(recommendations) >= top_k:
                    break
    
    return recommendations

def get_hybrid_recommendations(seed_track_ids: List[int], top_k: int = 10):
    """Hybrid recommendations combining graph and embedding methods"""
    graph_recs = get_graph_recommendations(seed_track_ids, top_k=20)
    emb_recs = get_embedding_recommendations(seed_track_ids, top_k=20)
    
    # Combine scores
    combined_scores = {}
    
    # Graph recommendations (weight: 0.6)
    for rec in graph_recs:
        track_id = rec['track_id']
        combined_scores[track_id] = {
            'score': rec['score'] * 0.6,
            'title': rec['title'],
            'genre': rec['genre'],
            'artist': rec['artist']
        }
    
    # Embedding recommendations (weight: 0.4)
    for rec in emb_recs:
        track_id = rec['track_id']
        if track_id in combined_scores:
            combined_scores[track_id]['score'] += rec['score'] * 0.4
        else:
            combined_scores[track_id] = {
                'score': rec['score'] * 0.4,
                'title': rec['title'],
                'genre': rec['genre'],
                'artist': rec['artist']
            }
    
    # Sort and format
    sorted_recs = sorted(combined_scores.items(), key=lambda x: x[1]['score'], reverse=True)[:top_k]
    
    recommendations = []
    for track_id, data in sorted_recs:
        recommendations.append({
            'track_id': track_id,
            'title': data['title'],
            'genre': data['genre'],
            'artist': data['artist'],
            'score': data['score']
        })
    
    return recommendations

@app.get("/genres")
async def get_genres():
    cursor = db_conn.cursor()
    cursor.execute('SELECT DISTINCT genre FROM tracks WHERE genre IS NOT NULL ORDER BY genre')
    genres = [row[0] for row in cursor.fetchall()]
    return {"genres": genres}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)