import logging
import numpy as np
import pyaudio
from matplotlib import pyplot as plt
from matplotlib.animation import FuncAnimation
import time
import asyncio

import ctypes
libc = ctypes.cdll.LoadLibrary('libc.so.6')
SYS_gettid = 186

logger = logging.getLogger('main')

RATE              = 16000
CHUNK_FRAMES      = 1280   # frames per 80ms chunk
CHUNK_BYTES       = 2560   # bytes per 80ms chunk: 1280 * 2
BBC_URL = "http://stream.live.vc.bbcmedia.co.uk/bbc_world_service"
MAX_QUEUE_DEPTH   = 500
INCHUNK = bytes(100)


class Hear:

    audio_queue = asyncio.Queue(maxsize=MAX_QUEUE_DEPTH)


    def callback(in_data,frame_count,time_info,status):
        # print("===============================================")
        # print("in callback")
        # print("chunk = ",in_data[0])
        # print("===============================================")
        # global INCHUNK
        # INCHUNK = in_data
        # asyncio.sleep(5)
        #print("new",libc.syscall(SYS_gettid))
        global wsqueue
        #print(wsqueue)
        try:
            wsqueue.put_nowait(in_data)
            #wsqueue.chunks_sent += 1
        except asyncio.QueueFull:
                    wsqueue.get_nowait()
                    wsqueue.put_nowait(in_data)
        return (in_data,pyaudio.paContinue)

    async def stream_chunk(self,ws):
        self.end = False
        chunk = CHUNK_FRAMES
        rate = RATE
        self.p = pyaudio.PyAudio()
        print(self)
        self.q = ws.audio_queue 
        print(self.q)

        try:
            self.stream = self.p.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=rate,
            input=True,
            frames_per_buffer=chunk,
            #input_device_index=4,
            stream_callback=Hear.callback
            )
            logger.info("stream object intiated")
            #self.stream.start_stream()
            logger.info("while loop in mic service starting")
            print(self.stream)
            global wsqueue
            wsqueue = ws.audio_queue
            print(wsqueue)
            self.stream.start_stream()
            if not self.stream.is_active():
                print("stopped")
            yield chunk


        except Exception as e:
            print(f"Caught exception in mic: {e}")
            logger.error(f"============== Error while streaming from bbc: {e} ============== ")

    
        
    async def stream_stop(self):
        logger.info(locals())
        print("in stream_stop func")
        print(self.stream)
        if 'stream' in locals():
            self.stream.stop_stream()
            self.stream.close()
        self.end = True

    async def close(self):
        print("closing request")
        logger.info("closing request")
        await self.stream_stop()
        self.p.terminate()