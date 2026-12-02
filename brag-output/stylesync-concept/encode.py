"""Pipe Playwright JPEG frames through FFmpeg's installed libx264 encoder.

Used on Windows when the standalone FFmpeg CLI lacks libx264. The FFmpeg DLL
from OBS provides encoding, and the FFmpeg CLI muxes the resulting AVC stream.
"""
import ctypes as c
import os
from pathlib import Path
import struct
import subprocess
import sys

import cv2
import numpy as np

PTR = c.c_void_p
INT = c.c_int
I64 = c.c_int64
WIDTH, HEIGHT, FPS = 1920, 1080, 60
YUV420P = 0

class Rational(c.Structure):
    _fields_ = [('num', INT), ('den', INT)]

# Prefixes from FFmpeg 7's public codec_par.h, frame.h and packet.h.
class Parameters(c.Structure):
    _fields_ = [
        ('codec_type', INT), ('codec_id', INT), ('codec_tag', c.c_uint32),
        ('extradata', PTR), ('extradata_size', INT), ('side_data', PTR),
        ('side_data_count', INT), ('format', INT), ('bit_rate', I64),
        ('bits_per_coded_sample', INT), ('bits_per_raw_sample', INT),
        ('profile', INT), ('level', INT), ('width', INT), ('height', INT),
        ('sample_aspect_ratio', Rational), ('framerate', Rational),
    ]

class Frame(c.Structure):
    _fields_ = [
        ('data', PTR * 8), ('linesize', INT * 8), ('extended_data', PTR),
        ('width', INT), ('height', INT), ('nb_samples', INT), ('format', INT),
        ('key_frame', INT), ('pict_type', INT), ('sample_aspect_ratio', Rational),
        ('pts', I64),
    ]

class Packet(c.Structure):
    _fields_ = [('buf', PTR), ('pts', I64), ('dts', I64), ('data', PTR), ('size', INT)]

def bind(dll, name, output, *inputs):
    function = getattr(dll, name)
    function.restype, function.argtypes = output, list(inputs)
    return function

def check(value, name):
    if value < 0:
        raise RuntimeError(f'{name} failed: {value}')
    return value

def encode(target, count):
    libpath = Path(os.environ.get('STYLESYNC_FFMPEG_DLL', r'C:\Program Files\obs-studio\bin\64bit'))
    dll_search = os.add_dll_directory(str(libpath))
    av = c.CDLL(str(libpath / 'avcodec-61.dll'))
    util = c.CDLL(str(libpath / 'avutil-59.dll'))
    find = bind(av, 'avcodec_find_encoder_by_name', PTR, c.c_char_p)
    name = b'libx264'
    codec = find(name)
    if not codec:
        raise RuntimeError('The selected FFmpeg DLL has no libx264 encoder')
    ctx = bind(av, 'avcodec_alloc_context3', PTR, PTR)(codec)
    par = bind(av, 'avcodec_parameters_alloc', c.POINTER(Parameters))()
    par.contents.codec_type = 0
    par.contents.codec_id = 27
    par.contents.width, par.contents.height = WIDTH, HEIGHT
    par.contents.format = YUV420P
    par.contents.sample_aspect_ratio = Rational(1, 1)
    par.contents.framerate = Rational(FPS, 1)
    check(bind(av, 'avcodec_parameters_to_context', INT, PTR, c.POINTER(Parameters))(ctx, par), 'configure')
    bind(av, 'avcodec_parameters_free', None, c.POINTER(c.POINTER(Parameters)))(c.byref(par))
    q = bind(util, 'av_opt_set_q', INT, PTR, c.c_char_p, Rational, INT)
    check(q(ctx, b'time_base', Rational(1, FPS), 0), 'time base')
    opt = bind(util, 'av_opt_set', INT, PTR, c.c_char_p, c.c_char_p, INT)
    for key, value in [(b'preset', b'fast'), (b'crf', b'16'), (b'bf', b'0'),
                       (b'g', b'120'), (b'threads', b'6'), (b'x264-params', b'force-cfr=1:repeat-headers=1')]:
        check(opt(ctx, key, value, 1), key.decode())
    check(bind(av, 'avcodec_open2', INT, PTR, PTR, PTR)(ctx, codec, None), 'open libx264')
    frame = bind(util, 'av_frame_alloc', c.POINTER(Frame))()
    pixels = frame.contents
    pixels.width, pixels.height, pixels.format = WIDTH, HEIGHT, YUV420P
    check(bind(util, 'av_frame_get_buffer', INT, c.POINTER(Frame), INT)(frame, 32), 'frame buffer')
    writable = bind(util, 'av_frame_make_writable', INT, c.POINTER(Frame))
    send = bind(av, 'avcodec_send_frame', INT, PTR, c.POINTER(Frame))
    recv = bind(av, 'avcodec_receive_packet', INT, PTR, c.POINTER(Packet))
    packet = bind(av, 'av_packet_alloc', c.POINTER(Packet))()
    unref = bind(av, 'av_packet_unref', None, c.POINTER(Packet))
    cv2.setNumThreads(2)
    frames_out = 0

    def drain(stream):
        nonlocal frames_out
        while True:
            status = recv(ctx, packet)
            if status in (-11, -541478725):  # EAGAIN, AVERROR_EOF
                return
            check(status, 'read encoder packet')
            stream.write(c.string_at(packet.contents.data, packet.contents.size))
            frames_out += 1
            unref(packet)

    with target.open('wb') as stream:
        for index in range(count):
            header = sys.stdin.buffer.read(4)
            if len(header) != 4:
                raise EOFError(f'Missing frame {index}')
            size, = struct.unpack('<I', header)
            jpeg = sys.stdin.buffer.read(size)
            if len(jpeg) != size:
                raise EOFError(f'Incomplete frame {index}')
            bgr = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
            if bgr is None or bgr.shape != (HEIGHT, WIDTH, 3):
                raise ValueError(f'Invalid photo buffer at frame {index}')
            yuv = cv2.cvtColor(bgr, cv2.COLOR_BGR2YUV_I420).reshape(-1)
            check(writable(frame), 'frame writable')
            offset = 0
            for plane, width, height in [(0, WIDTH, HEIGHT), (1, WIDTH//2, HEIGHT//2), (2, WIDTH//2, HEIGHT//2)]:
                address, stride = pixels.data[plane], pixels.linesize[plane]
                if stride == width:
                    c.memmove(address, yuv.ctypes.data + offset, width * height)
                else:
                    for row in range(height):
                        c.memmove(address + stride * row, yuv.ctypes.data + offset + width * row, width)
                offset += width * height
            pixels.pts = index
            check(send(ctx, frame), 'send frame')
            drain(stream)
        check(send(ctx, None), 'flush')
        drain(stream)
    bind(av, 'av_packet_free', None, c.POINTER(c.POINTER(Packet)))(c.byref(packet))
    bind(util, 'av_frame_free', None, c.POINTER(c.POINTER(Frame)))(c.byref(frame))
    ctx_pointer = PTR(ctx)
    bind(av, 'avcodec_free_context', None, c.POINTER(PTR))(c.byref(ctx_pointer))
    dll_search.close()
    if frames_out != count:
        raise RuntimeError(f'Encoded {frames_out} frames, expected {count}')

if __name__ == '__main__':
    executable, output, count = sys.argv[1:]
    out = Path(output)
    raw = out.parent / 'work' / 'frames.h264' if out.parent.name != 'work' else out.parent / 'codec-test.h264'
    encode(raw, int(count))
    command = [executable, '-hide_banner', '-loglevel', 'warning', '-y', '-r', '60',
               '-f', 'h264', '-i', str(raw), '-map', '0:v:0', '-an', '-c:v', 'copy',
               '-movflags', '+faststart', str(out)]
    print(subprocess.list2cmdline(command), flush=True)
    subprocess.run(command, stdin=subprocess.DEVNULL, check=True)

