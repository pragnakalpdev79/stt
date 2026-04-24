import logging
import numpy as np
import pyaudio
from matplotlib import pyplot as plt
from matplotlib.animation import FuncAnimation

import ctypes
libc = ctypes.cdll.LoadLibrary('libc.so.6')
SYS_gettid = 186

logger = logging.getLogger('main')

RATE              = 16000
CHUNK_FRAMES      = 1280   # frames per 80ms chunk
CHUNK_BYTES       = 2560   # bytes per 80ms chunk: 1280 * 2
BBC_URL = "http://stream.live.vc.bbcmedia.co.uk/bbc_world_service"
MAX_QUEUE_DEPTH   = 500

class Hear:

    async def callback(in_data,frame_count,time_info,status):
        print("===============================================")
        print("in callback")
        print(in_data)
        print("===============================================")
        in_data = 'test'
        print("new",libc.syscall(SYS_gettid))
        yield in_data,pyaudio.paContinue

    async def stream_chunk():
        chunk = CHUNK_FRAMES
        rate = RATE
        p = pyaudio.PyAudio() 

        try:
            stream = p.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=rate,
            input=True,
            frames_per_buffer=chunk,
            #input_device_index=4,
            stream_callback=Hear.callback
            )
            # d= stream.start_stream()
            print("stream object intiated")
            count = 1 
            #print(p.open.stream_callback())
            # while True:
            #     # late = stream.get_input_latency()
            #     # print(late)
            #     #data = stream.read(chunk, exception_on_overflow=True)
            #     # if not data:
            #     #     logger.warning("============== StreamingService Mic output empty. Stream ended.==============")
            #     #     break
    
            #     if count < 2:
            #         print("main",libc.syscall(SYS_gettid))
            #     count += 1
            chunk = stream.start_stream()
        except Exception as e:
            print(f"Caught exception in mic: {e}")
            logger.error(f"============== Error while streaming from bbc: {e} ============== ")

    
        
    async def stream_stop(self):
        if 'stream' in locals():
            self.stream.stop_stream()
            self.stream.close()

    async def close(self):
        self.stream_stop()
        self.p.terminate()