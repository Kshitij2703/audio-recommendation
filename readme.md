# EchoPrint - Music Recommendation System

A powerful music recommendation system using neural audio fingerprinting and graph networks.

## Features
- 🎵 Hybrid recommendations (graph + embeddings)
- 🔍 Smart search across tracks, artists, and genres
- 🎤 Audio identification (Shazam-like functionality)
- 🎲 Random music discovery
- 📊 Real-time statistics
- ⚡ Fast API backend with Streamlit UI

## Quick Start

### Prerequisites
- Python 3.8+
- Virtual environment (recommended)

### Installation

1. **Clone and setup**
```bash
git clone https://github.com/Kshitij2703/audio-recommendation.git
cd audio-recommendation
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

2. **Install dependencies**
```bash
cd backend && pip install -r requirements.txt
cd ../frontend && pip install -r requirements.txt
```

3. **Download required files**
Place these files in `data/` directory:
- `echoprint.db` (1GB+ SQLite database)
- `recommendation_model.pkl` (ML model)
- `track_similarity_graph.gpickle` (Graph data)
- `fma_small/` (Audio files directory)

4. **Build fingerprint database** (Optional - for audio identification)
```bash
python build_database.py
```

5. **Start the application**
```bash
./start.sh
```

## Usage

- **Backend API**: http://localhost:8000
- **Frontend UI**: http://localhost:8501

### Manual Start
```bash
# Terminal 1 - Backend
source venv/bin/activate
cd backend
uvicorn main:app --host 0.0.0.0 --port 8000

# Terminal 2 - Frontend  
source venv/bin/activate
cd frontend
streamlit run app.py
```

## API Endpoints

- `GET /health` - Health check
- `GET /stats` - Database statistics
- `GET /search?query=...` - Search tracks
- `GET /track/{id}` - Get track details
- `GET /random-tracks` - Random exploration
- `POST /recommendations` - Get recommendations
- `POST /identify` - Audio identification

## Technology Stack

- **Backend**: FastAPI, NetworkX, scikit-learn
- **Frontend**: Streamlit
- **Database**: SQLite
- **ML**: OpenL3 embeddings, Graph Neural Networks
- **Audio**: librosa, resampy for fingerprinting

## Audio Identification

The system uses audio fingerprinting similar to Shazam:
- Supports MP3, WAV, OGG, M4A, FLAC
- Works best with studio recordings
- 10-30 seconds of clear audio recommended
- Acoustic/live versions may not match studio recordings

## File Structure

```
audio-recommendation/
├── backend/           # FastAPI server
├── frontend/          # Streamlit UI
├── data/             # Databases and models (gitignored)
├── audio_fingerprinting.py
├── build_database.py
├── start.sh
└── README.md
```

## Development

### Building Fingerprint Database
```bash
python build_database.py  # Processes ~8000 tracks in 2-3 minutes
```

### Testing Audio Identification
```bash
python debug_audio.py  # Test fingerprinting on sample files
```

## Troubleshooting

**Audio identification not working:**
- Ensure `resampy` is installed: `pip install resampy`
- Rebuild fingerprint database: `python build_database.py`
- Check if audio files exist in `data/fma_small/`

**Large files not in repository:**
- Files >30MB are gitignored
- Download separately: echoprint.db, fma_small/, models

**Dependencies missing:**
```bash
pip install fastapi uvicorn streamlit librosa resampy scikit-learn networkx
```

## License
MIT
