from audio_fingerprinting import build_database

print("Rebuilding fingerprint database with proper hashes...")

build_database(
    'data/fma_small/fma_small',
    'data/echoprint.db', 
    'data/fingerprints.db',
    duration=5
)
