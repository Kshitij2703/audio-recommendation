from audio_fingerprinting import build_database
import os
import time

# Your paths
AUDIO_DIR = "/Users/kshitijnavale/Desktop/music system/data/fma_small/fma_small"
METADATA_DB = "/Users/kshitijnavale/Desktop/music system/data/echoprint.db"
FINGERPRINT_DB = "/Users/kshitijnavale/Desktop/music system/data/fingerprints.db"

if __name__ == "__main__":
    # Remove old database
    if os.path.exists(FINGERPRINT_DB):
        print("Removing old database...")
        os.remove(FINGERPRINT_DB)
    
    print("\n" + "="*60)
    print("Building Fingerprint Database")
    print("="*60)
    print("\nOptimizations:")
    print("  • 20 seconds per track")
    print("  • 8000 Hz sample rate")
    print("  • Batch database inserts")
    print("\nExpected time: 2-3 minutes")
    print("="*60 + "\n")
    
    time.sleep(2)
    
    start = time.time()
    
    fp, db = build_database(
        audio_dir=AUDIO_DIR,
        metadata_db=METADATA_DB,
        fingerprint_db=FINGERPRINT_DB,
        duration=20
    )
    
    elapsed = time.time() - start
    minutes = int(elapsed // 60)
    seconds = int(elapsed % 60)
    
    print(f"\n✓ Built in {minutes}m {seconds}s")
    print(f"Database: {FINGERPRINT_DB}")
    
    size_mb = os.path.getsize(FINGERPRINT_DB) / 1024 / 1024
    print(f"Size: {size_mb:.1f} MB")
    
    print("\nNext: Run test_identification.py")