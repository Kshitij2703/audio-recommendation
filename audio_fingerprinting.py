import librosa
import numpy as np
from scipy.ndimage import maximum_filter
import os
from typing import List, Tuple, Dict
import sqlite3
from tqdm import tqdm
import warnings
import logging

# Suppress all warnings
warnings.filterwarnings('ignore')
logging.getLogger().setLevel(logging.ERROR)


class AudioFingerprinter:
    """Audio fingerprinting that actually works"""
    
    def __init__(self):
        self.sample_rate = 8000
        self.window_size = 1024
        self.hop_length = 512
        self.peak_neighborhood = 8
    
    def load_audio(self, file_path: str, duration: float = 20) -> np.ndarray:
        """Load audio - fast version"""
        try:
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                # Use faster loading with offset to skip file header issues
                audio, _ = librosa.load(
                    file_path, 
                    sr=self.sample_rate, 
                    duration=duration, 
                    mono=True,
                    res_type='kaiser_fast',
                    offset=0.1  # Skip first 0.1s to avoid header corruption
                )
            
            if len(audio) >= self.sample_rate * 0.5:
                return audio
                
        except Exception:
            pass
        
        return None
    
    def compute_spectrogram(self, audio: np.ndarray) -> np.ndarray:
        """Compute spectrogram"""
        stft = librosa.stft(
            audio, 
            n_fft=self.window_size, 
            hop_length=self.hop_length,
            center=False
        )
        
        spec = np.abs(stft)
        spec = np.log1p(spec * 100)
        return spec
    
    def find_peaks(self, spec: np.ndarray) -> List[Tuple[int, int]]:
        """Find spectral peaks"""
        neighborhood = np.ones((self.peak_neighborhood, self.peak_neighborhood))
        local_max = maximum_filter(spec, footprint=neighborhood) == spec
        
        threshold = np.percentile(spec, 80)
        peaks = np.logical_and(local_max, spec > threshold)
        
        peak_coords = np.argwhere(peaks)
        
        # Limit peaks
        if len(peak_coords) > 500:
            peak_coords = peak_coords[:500]
        
        return [(int(t), int(f)) for f, t in peak_coords]
    
    def generate_hashes(self, peaks: List[Tuple[int, int]]) -> List[Tuple[str, int]]:
        """Generate hashes from peaks"""
        if not peaks:
            return []
        
        peaks = sorted(peaks)
        hashes = []
        fan_value = 8
        max_dt = 100
        
        for i, (t1, f1) in enumerate(peaks):
            for j in range(i + 1, min(i + fan_value + 1, len(peaks))):
                t2, f2 = peaks[j]
                dt = t2 - t1
                
                if 0 < dt <= max_dt:
                    # Create proper numeric hash instead of string
                    hash_val = str(hash((f1, f2, dt)) & 0xFFFFFFFF)
                    hashes.append((hash_val, t1))
                    
                    if len(hashes) >= 1000:
                        return hashes
        
        return hashes
    
    def fingerprint_file(self, file_path: str, duration: float = 20) -> List[Tuple[str, int]]:
        """Main fingerprinting function"""
        audio = self.load_audio(file_path, duration)
        
        if audio is None:
            return []
        
        try:
            spec = self.compute_spectrogram(audio)
            peaks = self.find_peaks(spec)
            hashes = self.generate_hashes(peaks)
            return hashes
        except Exception:
            return []


class FingerprintDatabase:
    """Database for fingerprints"""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.conn = None
        self.cursor = None
        self.buffer = []
        self.batch_size = 1000
        self.init_db()
    
    def init_db(self):
        """Initialize database"""
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        
        c.execute('PRAGMA synchronous = OFF')
        c.execute('PRAGMA journal_mode = OFF')
        c.execute('PRAGMA locking_mode = EXCLUSIVE')
        c.execute('PRAGMA cache_size = 100000')
        
        c.execute('''
            CREATE TABLE IF NOT EXISTS fingerprints (
                hash TEXT,
                track_id INTEGER,
                time_offset INTEGER
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def open(self):
        """Open persistent connection"""
        self.conn = sqlite3.connect(self.db_path)
        self.cursor = self.conn.cursor()
        self.cursor.execute('PRAGMA synchronous = OFF')
        self.cursor.execute('PRAGMA journal_mode = OFF')
        self.cursor.execute('BEGIN TRANSACTION')
    
    def add(self, track_id: int, hashes: List[Tuple[str, int]]):
        """Add hashes to buffer"""
        for h, offset in hashes:
            self.buffer.append((h, track_id, offset))
        
        if len(self.buffer) >= self.batch_size:
            self.flush()
    
    def flush(self):
        """Write buffer to database"""
        if not self.buffer or self.cursor is None:
            return
        
        self.cursor.executemany(
            'INSERT INTO fingerprints VALUES (?, ?, ?)',
            self.buffer
        )
        self.buffer = []
    
    def close(self):
        """Close connection and create index"""
        if self.buffer:
            self.flush()
        
        if self.conn:
            self.cursor.execute('COMMIT')
            print("\nCreating index...")
            self.cursor.execute('CREATE INDEX IF NOT EXISTS idx_hash ON fingerprints(hash)')
            self.conn.commit()
            self.conn.close()
    
    def match(self, query_hashes: List[Tuple[str, int]], min_matches: int = 5):
        """Match query hashes"""
        if not query_hashes:
            return []
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        hash_dict = {h: offset for h, offset in query_hashes}
        hash_list = list(hash_dict.keys())
        
        all_results = []
        batch_size = 500
        
        for i in range(0, len(hash_list), batch_size):
            batch = hash_list[i:i + batch_size]
            placeholders = ','.join('?' * len(batch))
            cursor.execute(
                f'SELECT track_id, hash, time_offset FROM fingerprints WHERE hash IN ({placeholders})',
                batch
            )
            all_results.extend(cursor.fetchall())
        
        conn.close()
        
        if not all_results:
            return []
        
        # Time alignment
        alignments = {}
        for track_id, hash_val, db_offset in all_results:
            query_offset = hash_dict.get(hash_val)
            if query_offset is not None:
                time_delta = db_offset - query_offset
                key = (track_id, time_delta)
                alignments[key] = alignments.get(key, 0) + 1
        
        # Best alignment per track
        track_scores = {}
        for (track_id, _), count in alignments.items():
            if track_id not in track_scores or count > track_scores[track_id]:
                track_scores[track_id] = count
        
        # Filter and calculate confidence
        results = []
        total = len(query_hashes)
        
        for track_id, count in track_scores.items():
            if count >= min_matches:
                confidence = count / total
                results.append((track_id, count, confidence))
        
        results.sort(key=lambda x: x[1], reverse=True)
        return results


def build_database(audio_dir: str, metadata_db: str, fingerprint_db: str, duration: float = 20):
    """Build fingerprint database"""
    
    print("Initializing...")
    fp = AudioFingerprinter()
    db = FingerprintDatabase(fingerprint_db)
    
    # Get track list
    conn = sqlite3.connect(metadata_db)
    cursor = conn.cursor()
    cursor.execute('SELECT track_id, filepath FROM tracks ORDER BY track_id')
    tracks = cursor.fetchall()
    conn.close()
    
    print(f"Processing {len(tracks)} tracks ({duration}s each)...\n")
    
    db.open()
    
    success = 0
    failed = 0
    total_hashes = 0
    not_found = 0
    
    for track_id, db_filepath in tqdm(tracks, ncols=100):
        # Build actual file path
        parts = db_filepath.split('/')
        folder = parts[-2]
        filename = parts[-1]
        file_path = os.path.join(audio_dir, folder, filename)
        
        if not os.path.exists(file_path):
            not_found += 1
            if not_found <= 3:  # Print first 3 missing files
                print(f"\nFile not found: {file_path}")
            failed += 1
            continue
        
        # Fingerprint
        hashes = fp.fingerprint_file(file_path, duration)
        
        if hashes:
            db.add(track_id, hashes)
            success += 1
            total_hashes += len(hashes)
        else:
            failed += 1
    
    db.close()
    
    avg = total_hashes / success if success > 0 else 0
    
    print(f"\n{'='*60}")
    print(f"✓ Complete!")
    print(f"  Success: {success:,}")
    print(f"  Failed: {failed:,}")
    print(f"    - Files not found: {not_found:,}")
    print(f"    - Audio processing errors: {failed - not_found:,}")
    print(f"  Total hashes: {total_hashes:,}")
    print(f"  Avg per track: {avg:.0f}")
    print(f"{'='*60}")
    
    return fp, db


def identify_song(query_file: str, fp: AudioFingerprinter, db: FingerprintDatabase, 
                 metadata_db: str, duration: float = 15) -> Dict:
    """Identify a song"""
    
    print(f"\nAnalyzing {os.path.basename(query_file)}...")
    
    query_hashes = fp.fingerprint_file(query_file, duration)
    
    if not query_hashes:
        return {"error": "Could not generate fingerprints"}
    
    print(f"Generated {len(query_hashes)} hashes")
    print("Searching database...")
    
    matches = db.match(query_hashes, min_matches=5)
    
    if not matches:
        return {"error": "No matches found", "query_hashes": len(query_hashes)}
    
    # Get track info
    conn = sqlite3.connect(metadata_db)
    cursor = conn.cursor()
    
    results = []
    for track_id, match_count, confidence in matches[:5]:
        cursor.execute('''
            SELECT t.title, a.name, t.genre 
            FROM tracks t
            LEFT JOIN artists a ON t.artist_id = a.artist_id
            WHERE t.track_id = ?
        ''', (track_id,))
        
        row = cursor.fetchone()
        if row:
            results.append({
                "track_id": track_id,
                "title": row[0],
                "artist": row[1],
                "genre": row[2],
                "matches": match_count,
                "confidence": confidence
            })
    
    conn.close()
    
    return {"query_hashes": len(query_hashes), "matches": results}