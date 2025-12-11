#!/usr/bin/env python3

import sqlite3
import os
from audio_fingerprinting import AudioFingerprinter
from tqdm import tqdm

# Paths
AUDIO_DIR = "/Users/kshitijnavale/Desktop/music system/data/fma_small/fma_small"
METADATA_DB = "/Users/kshitijnavale/Desktop/music system/data/echoprint.db"
FINGERPRINT_DB = "/Users/kshitijnavale/Desktop/music system/data/fingerprints.db"

print("Fast Fingerprint Builder")
print("=" * 40)

# Remove old database
if os.path.exists(FINGERPRINT_DB):
    os.remove(FINGERPRINT_DB)

# Get tracks
conn = sqlite3.connect(METADATA_DB)
cursor = conn.cursor()
cursor.execute('SELECT track_id, filepath FROM tracks')
tracks = cursor.fetchall()
conn.close()

print(f"Processing {len(tracks)} tracks...")

# Initialize fingerprinter
fp = AudioFingerprinter()
fp.init_database(FINGERPRINT_DB)

# Process in smaller batches
batch_size = 100
success = 0
failed = 0

for i in tqdm(range(0, len(tracks), batch_size), desc="Batches"):
    batch = tracks[i:i+batch_size]
    batch_hashes = []
    
    for track_id, db_filepath in batch:
        parts = db_filepath.split('/')
        folder = parts[-2]
        filename = parts[-1]
        file_path = os.path.join(AUDIO_DIR, folder, filename)
        
        if os.path.exists(file_path):
            hashes = fp.fingerprint_file(file_path, duration=10)  # Shorter duration
            if hashes:
                for hash_val, time_offset in hashes:
                    batch_hashes.append((hash_val, track_id, time_offset))
                success += 1
            else:
                failed += 1
        else:
            failed += 1
    
    # Insert batch
    if batch_hashes:
        fp.insert_hashes(batch_hashes)

fp.create_index()
fp.close()

print(f"\nComplete!")
print(f"Success: {success}")
print(f"Failed: {failed}")
print(f"Database: {FINGERPRINT_DB}")
