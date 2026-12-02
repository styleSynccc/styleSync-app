"""Verify MP4 metadata, decode representative video frames and measure the final hold."""
from pathlib import Path
import json
import struct
import sys

import cv2
import numpy as np

movie = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name('StyleSync-Concept-Film.mp4')
data = movie.read_bytes()

def boxes(payload):
    offset = 0
    while offset < len(payload):
        size, kind = struct.unpack_from('>I4s', payload, offset)
        start = offset + 8
        if size == 1:
            size, = struct.unpack_from('>Q', payload, start)
            start += 8
        if size == 0:
            size = len(payload) - offset
        assert size >= start - offset and offset + size <= len(payload)
        yield kind, payload[start:offset+size]
        offset += size

def child(payload, kind):
    return next(body for name, body in boxes(payload) if name == kind)

root = dict(boxes(data))
assert list(root).index(b'moov') < list(root).index(b'mdat'), 'Missing faststart'
tracks = [body for kind, body in boxes(root[b'moov']) if kind == b'trak']
assert len(tracks) == 1, 'Expected exactly one track'
media = child(tracks[0], b'mdia')
assert child(media, b'hdlr')[8:12] == b'vide'
media_header = child(media, b'mdhd')
timescale, duration = struct.unpack_from('>II', media_header, 12) if media_header[0] == 0 else struct.unpack_from('>IQ', media_header, 20)
assert duration == timescale * 90
samples = child(child(media, b'minf'), b'stbl')
assert child(samples, b'stsd')[12:16] == b'avc1'
sample_count, = struct.unpack_from('>I', child(samples, b'stsz'), 8)
assert sample_count == 5400
table = child(samples, b'stts')
entries, = struct.unpack_from('>I', table, 4)
timing = list(struct.iter_unpack('>II', table[8:8+entries*8]))
assert sum(count for count, step in timing) == 5400
assert all(step * 60 == timescale for count, step in timing)

vid = cv2.VideoCapture(str(movie))
assert vid.isOpened() and vid.get(cv2.CAP_PROP_FPS) == 60 and vid.get(cv2.CAP_PROP_FRAME_COUNT) == 5400
frames = {}
for i in [189, 558, 1212, 2547, 2688, 3294, 3453, 4608, 5160, 5280, 5399]:
    vid.set(cv2.CAP_PROP_POS_FRAMES, i)
    ok, frame = vid.read()
    assert ok and frame.shape[:2] == (1080, 1920), f'Sample {i} failed to decode'
    if i >= 5160:
        frames[i] = frame
vid.release()
hold_mae = {i: float(np.mean(cv2.absdiff(frame, frames[5160]))) for i, frame in frames.items()}
assert max(hold_mae.values()) <= .1, 'Final hero changes after 86 seconds'
print(json.dumps({'duration_seconds': 90, 'width': 1920, 'height': 1080,
                  'fps': 60, 'frames': sample_count, 'video_codec': 'H.264',
                  'audio_streams': 0, 'faststart': True, 'final_hold_mean_pixel_difference': hold_mae}, indent=2))

