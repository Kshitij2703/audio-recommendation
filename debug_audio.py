#!/usr/bin/env python3

import sqlite3
import os
from audio_fingerprinting import AudioFingerprinter

# Paths
AUDIO_DIR = "/Users/kshitijnavale/Desktop/music system/data/fma_small/fma_small"
METADATA_DB = "/Users/kshitijnavale/Desktop/music system/data/echoprint.db"

print("=== Audio Processing Debug ===\n")

# Get first 10 tracks
conn = sqlite3.connect(METADATA_DB)
cursor = conn.cursor()
cursor.execute('SELECT track_id, filepath FROM tracks LIMIT 10')
tracks = cursor.fetchall()
conn.close()

print(f"Testing {len(tracks)} tracks...\n")

fp = AudioFingerprinter()

for i, (track_id, db_filepath) in enumerate(tracks, 1):
    print(f"{i}. Track ID: {track_id}")
    print(f"   DB Path: {db_filepath}")
    
    # Build file path
    parts = db_filepath.split('/')
    folder = parts[-2]
    filename = parts[-1]
    file_path = os.path.join(AUDIO_DIR, folder, filename)
    
    print(f"   Local Path: {file_path}")
    print(f"   Exists: {os.path.exists(file_path)}")
    
    if os.path.exists(file_path):
        # Try to load audio
        audio = fp.load_audio(file_path, duration=5)  # Just 5 seconds for testing
        if audio is not None:
            print(f"   ✓ Audio loaded: {len(audio)} samples")
            
            # Try fingerprinting
            hashes = fp.fingerprint_file(file_path, duration=5)
            print(f"   ✓ Fingerprints: {len(hashes)} hashes")
        else:
            print(f"   ✗ Failed to load audio")
    else:
        print(f"   ✗ File not found")
    
    print()

print("=== Summary ===")
print("If files exist but audio loading fails, it's likely corrupted MP3s.")
print("If files don't exist, there's a path issue.")
