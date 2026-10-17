from audio_fingerprinting import build_database

print("Building with 5-second samples for speed...")

build_database(
    'data/fma_small/fma_small',
    'data/echoprint.db', 
    'data/fingerprints.db',
    duration=5
)
