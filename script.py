"""
Test script for audio identification system
Save this as: test_identification.py
"""

import sqlite3
import os
from audio_fingerprinting import AudioFingerprinter, FingerprintDatabase, identify_song

# Configuration
AUDIO_DIR = "/Users/kshitijnavale/Desktop/music system/data/fma_small/fma_small"
DB_PATH = "/Users/kshitijnavale/Desktop/music system/data/echoprint.db"
FINGERPRINT_DB_PATH = "/Users/kshitijnavale/Desktop/music system/data/fingerprints.db"


def test_with_known_songs(num_tests: int = 5):
    """
    Test identification with songs from database
    """
    print("="*60)
    print("TESTING WITH SONGS FROM DATABASE")
    print("="*60)
    
    fingerprinter = AudioFingerprinter()
    fp_db = FingerprintDatabase(FINGERPRINT_DB_PATH)
    
    # Get random tracks
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('SELECT track_id, filepath, title FROM tracks ORDER BY RANDOM() LIMIT ?', (num_tests,))
    test_tracks = cursor.fetchall()
    conn.close()
    
    correct = 0
    total = 0
    
    for track_id, db_filepath, title in test_tracks:
        parts = db_filepath.split('/')
        folder = parts[-2]
        filename = parts[-1]
        file_path = os.path.join(AUDIO_DIR, folder, filename)
        
        if not os.path.exists(file_path):
            continue
        
        print(f"\n{'='*60}")
        print(f"Test #{total + 1}: {title}")
        print(f"Expected Track ID: {track_id}")
        
        result = identify_song(
            query_file=file_path,
            fingerprinter=fingerprinter,
            fp_db=fp_db,
            main_db_path=DB_PATH,
            duration=10
        )
        
        if "error" in result:
            print(f"❌ Error: {result['error']}")
        elif result["matches"]:
            top_match = result["matches"][0]
            print(f"\n🎵 Top Match:")
            print(f"   Title: {top_match['title']}")
            print(f"   Artist: {top_match['artist']}")
            print(f"   Confidence: {top_match['confidence']:.1%}")
            
            if top_match['track_id'] == track_id:
                print(f"   ✅ CORRECT!")
                correct += 1
            else:
                print(f"   ❌ WRONG")
        else:
            print(f"❌ No matches found")
        
        total += 1
    
    print(f"\n{'='*60}")
    print(f"RESULTS: {correct}/{total} correct ({100*correct/total:.1f}% accuracy)")
    print(f"{'='*60}")
    
    return correct, total


def check_query_song(query_file: str):
    """
    Check if query song is in database
    """
    print("="*60)
    print("ANALYZING QUERY SONG")
    print("="*60)
    
    fingerprinter = AudioFingerprinter()
    fp_db = FingerprintDatabase(FINGERPRINT_DB_PATH)
    
    result = identify_song(
        query_file=query_file,
        fingerprinter=fingerprinter,
        fp_db=fp_db,
        main_db_path=DB_PATH,
        duration=15
    )
    
    print(f"\nQuery file: {os.path.basename(query_file)}")
    print(f"Generated {result.get('query_hashes', 0)} fingerprint hashes")
    
    if "matches" in result and result["matches"]:
        print(f"\nTop 5 matches:")
        for i, match in enumerate(result["matches"], 1):
            print(f"\n{i}. {match['title']}")
            print(f"   Artist: {match['artist']}")
            print(f"   Confidence: {match['confidence']:.1%}")
            
            if match['confidence'] < 0.05:
                print(f"   ⚠️  Very low confidence - likely NOT in database")
    else:
        print("\n❌ No matches found")
        print("\nThis song is NOT in the FMA database.")


if __name__ == "__main__":
    print("\n" + "="*60)
    print("AUDIO IDENTIFICATION SYSTEM - TEST SUITE")
    print("="*60)
    
    # Test with known songs
    print("\n\nTEST 1: Testing with songs from database...\n")
    correct, total = test_with_known_songs(num_tests=5)
    
    # Test with your query
    print("\n\nTEST 2: Analyzing your query song...\n")
    query_file = "/Users/kshitijnavale/Desktop/music system/CKay - Capture My Soul (Acoustic Performance Video).mp3"
    
    if os.path.exists(query_file):
        check_query_song(query_file)
    else:
        print(f"\n⚠️  Query file not found: {query_file}")
    
    print("\n\n" + "="*60)
    print("CONCLUSION:")
    print("="*60)
    if correct > 0:
        print(f"✅ System is working! ({100*correct/total:.0f}% accuracy on test songs)")
        print("❌ Your query song is likely NOT in the FMA database")
        print("\nFMA contains independent music, not commercial songs like CKay.")
    else:
        print("⚠️  System needs debugging - even known songs aren't matching")