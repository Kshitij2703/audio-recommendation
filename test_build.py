from audio_fingerprinting import build_database

print("Building with 5-second samples for speed...")

build_database(
    '/Users/kshitijnavale/Desktop/music system/data/fma_small/fma_small',
    '/Users/kshitijnavale/Desktop/music system/data/echoprint.db', 
    '/Users/kshitijnavale/Desktop/music system/data/fingerprints.db',
    duration=5
)
