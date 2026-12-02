from pathlib import Path
import struct
import cv2

movie = Path(__file__).resolve().parents[1] / 'StyleSync-Feature-Ad.mp4'
data = movie.read_bytes()
def boxes(payload):
    offset = 0
    while offset < len(payload):
        length, name = struct.unpack_from('>I4s', payload, offset)
        assert length >= 8 and offset + length <= len(payload)
        yield name, payload[offset:offset+length]
        offset += length
parts = dict(boxes(data))
assert list(parts) == [b'ftyp', b'mdat', b'moov']
movie_info = bytearray(parts[b'moov'])
chunk_offset_tag = movie_info.index(b'stco')
assert struct.unpack_from('>I',movie_info,chunk_offset_tag+8)[0] == 1
previous_offset = struct.unpack_from('>I',movie_info,chunk_offset_tag+12)[0]
struct.pack_into('>I',movie_info,chunk_offset_tag+12,previous_offset+len(movie_info))
assert movie_info.count(b'trak')==1 and b'vide' in movie_info and b'soun' not in movie_info
temp = movie.with_suffix('.tmp')
temp.write_bytes(parts[b'ftyp'] + movie_info + parts[b'mdat'])
temp.replace(movie)
capture=cv2.VideoCapture(str(movie))
frames=int(capture.get(cv2.CAP_PROP_FRAME_COUNT)); fps=capture.get(cv2.CAP_PROP_FPS)
assert capture.isOpened() and frames == 2700 and fps == 30
capture.set(cv2.CAP_PROP_POS_FRAMES,2699)
ok,frame=capture.read();assert ok and frame.shape[:2]==(1080,1920)
capture.release()
print(f'{frames} frames, {fps} fps, one video track, no audio, {movie.stat().st_size:,} bytes.')

