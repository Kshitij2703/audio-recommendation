from audio_fingerprinting import build_database

print("Rebuilding fingerprint database with proper hashes...")

build_database(
    '/Users/kshitijnavale/Desktop/music system/data/fma_small/fma_small',
    '/Users/kshitijnavale/Desktop/music system/data/echoprint.db', 
    '/Users/kshitijnavale/Desktop/music system/data/fingerprints.db',
    duration=5
)
