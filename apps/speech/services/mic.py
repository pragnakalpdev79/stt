import logging
import numpy as np
import pyaudio
from matplotlib import pyplot as plt
from matplotlib.animation import FuncAnimation


logger = logging.getLogger('main')

RATE              = 16000
CHUNK_FRAMES      = 1280   # frames per 80ms chunk
CHUNK_BYTES       = 2560   # bytes per 80ms chunk: 1280 * 2
BBC_URL = "http://stream.live.vc.bbcmedia.co.uk/bbc_world_service"
MAX_QUEUE_DEPTH   = 500

class Hear:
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
            )
            print("stream object intiated")
            while True:
                # late = stream.get_input_latency()
                # print(late)
                data = stream.read(chunk, exception_on_overflow=True)
                if not data:
                    logger.warning("============== StreamingService Mic output empty. Stream ended.==============")
                    break
                yield data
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