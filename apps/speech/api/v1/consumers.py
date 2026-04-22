# Standard Library Imports
import logging
import json
import pyaudio
import time
import pylab
import asyncio
import numpy as np
import os
from matplotlib import pyplot as plt
from matplotlib.animation import FuncAnimation
from ...services.urlstream import StreamingService
from deepgram import DeepgramClient
from dotenv import load_dotenv

# Third-Party Imports (Django)
from django.core.cache import cache
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from drf_spectacular_websocket.decorators import extend_ws_schema
from deepgram import AsyncDeepgramClient
from deepgram.core.events import EventType

load_dotenv()

logger = logging.getLogger('main')

RATE              = 16000
CHUNK_FRAMES      = 1280   # frames per 80ms chunk
CHUNK_BYTES       = 2560   # bytes per 80ms chunk: 1280 * 2
BBC_URL = "http://stream.live.vc.bbcmedia.co.uk/bbc_world_service"
MAX_QUEUE_DEPTH   = 50 

class Hear(object):
    def __init__(self,device=None,startStreaming=True):
        logger.info("Initializing ...")
        self.chunk = CHUNK_FRAMES
        self.rate = RATE
        self.p = pyaudio.PyAudio()
        if startStreaming:
            self.stream_start()

    def stream_read(self):
        raw  = self.stream.read(self.chunk, exception_on_overflow=False)
        data = np.frombuffer(raw,dtype=np.int16)
        return raw,data
    
    def stream_start(self):
        print("Starrting the mic")
        self.stream=self.p.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=self.rate,
            input=True,
            frames_per_buffer=self.chunk,
            #input_device_index=4,
        )
        
    def stream_stop(self):
        if 'stream' in locals():
            self.stream.stop_stream()
            self.stream.close()

    def close(self):
        self.stream_stop()
        self.p.terminate()

#=============================================================================
# 1. Audio Consumer
class AudioConsumer(AsyncWebsocketConsumer):

    #-----------------------------------------
    # 1.1 Audio Consumer connecting
    async def connect(self):
        self.room_name = "TTS"
        self.room_group_name = "ttspipeline"
        await self.channel_layer.group_add(self.room_group_name, self.channel_name)
        await self.accept()
        #-----------------------------------------
         # 1.3 Intiated the audio queue
        self.audio_queue    = asyncio.Queue(maxsize=MAX_QUEUE_DEPTH)
        self.chunks_sent    = 0     # Chunks forwarded to Deepgram
        self.chunks_dropped = 0     # Chunks dropped (silence or backpressure)
        self.bbc_task       = None  # Handle for BBC streaming task
        #-----------------------------------------
         # 1.2 feeding chunks into deepgram connection
        self.dg_task = asyncio.create_task(self.deepgram_processor())
        #deepgram_processor is the corouine here,which runs in async
        # hence here it will initiate the connection and wait for the chunks
        #when it recieves it will send it to deepgram
        logger.info(f"User joined group: {self.room_group_name}")
        print(f"User joined group: {self.room_group_name}")

    async def disconnect(self, close_code):
        logger.info(f"[DISCONNECT] Code: {close_code}")
        # Cancel BBC task if running
        if self.bbc_task and not self.bbc_task.done():
            self.bbc_task.cancel()
        await self.audio_queue.put(None)
        if hasattr(self, 'dg_task'):
            self.dg_task.cancel()
        await self.channel_layer.group_discard(self.room_group_name, self.channel_name)
        
    async def receive(self, text_data=None, bytes_data=None):
        # --- Mode B: JSON command from client ---
        if text_data:
            try:
                data = json.loads(text_data)
                mode= data.get('mode', '')
                if mode == 'start_news':
                    logger.info("BBC stream command received.")
                    #-----------------------------------------
                    # 1.4 Starting BBC STREAM
                    self.bbc_task = asyncio.create_task(self.stream_bbc())
                elif mode == 'stop_news':
                    if self.bbc_task and not self.bbc_task.done():
                        self.bbc_task.cancel()
                else:
                    logger.warning(f" Unknown command: {mode}")
            except Exception as e:
                print(f"Caught: {e}")

                
    async def stream_bbc(self):
        try:
            logger.info(f"====IN stream_bbc(),stream starting === ")
            print("starting your stream")
            async for chunk in StreamingService.stream_chunks(BBC_URL):
                try:
                    #-----------------------------------------
                     # 1.5 Adding the captured chunks to queue
                    self.audio_queue.put_nowait(chunk)
                    self.chunks_sent += 1
                except asyncio.QueueFull:
                    self.audio_queue.get_nowait()
                    self.audio_queue.put_nowait(chunk)
        except asyncio.CancelledError:
            logger.info("BBC Stream task cancelled.")
        except Exception as e:
            print(f"Caught: {e}")
            logger.error(f"Stream error: {e}")

    async def test():
        print("worked")

#=========================================================================
# Deepgram Flux Processor
#=========================================================================
    #-----------------------------------------
    # 1.2 Intiating deepgram connection and waiting for chunks from the queue
    async def deepgram_processor(self):
        try:
            client  = AsyncDeepgramClient(api_key=os.getenv('DEEPGRAM_API_KEY'))
            options = {
                "model":       "flux-general-en",
                "encoding":    "linear16",
                "sample_rate": RATE,
                "eot_threshold": 0.7,
            }
            async with client.listen.v2.connect(**options) as connection:
                def testing(event):
                    print("worked")
                    logger.info("worked")
                connection.on(EventType.OPEN,testing)
                connection.on(EventType.MESSAGE, self.on_message)
                connection.on(EventType.ERROR,   self.on_error)
                logger.info("Deepgram Flux connection established.")
                print("Deepgram Flux connection established.")
                while True:
                    chunk = await self.audio_queue.get() 
                    #-----------------------------------------
                     # 1.5 This awaits the chunk and then sends it to deepgram
                    #print(chunk[0])
                    if chunk is None:
                        break
                    await connection._send(chunk)
                    self.audio_queue.task_done()


        except asyncio.CancelledError:
            logger.info("Processor task cancelled.")
            print(" Processor task cancelled.")
        except Exception as e:
            logger.error(f"DG Error: {e}")
            print(f"DG Error: {e}")

   #=========================================================================
   # Deepgram Event Callbacks
   #=========================================================================
    async def on_message(message):
        try:
            print("hello")
            print(f"received {result}")
            print("hello")
            msg_type = getattr(message, "type", "Unknown")
        except Exception as e:
            print(f"Caught: {e}")
            logger.error(f"[on_message] Error: {e}")


    async def on_error(self, self_client, error, **kwargs):
        print(f"DG Error: {error}")
        logger.error(f"DG Error event: {error}")
