# Standard Library Imports
import logging
import json
import pyaudio
import time
import pylab
import time 
import asyncio
import numpy as np
import threading
import os
from matplotlib import pyplot as plt
from matplotlib.animation import FuncAnimation
from ...services.urlstream import StreamingService
from ...services.deepgram import FluxService
from ...services.mic import Hear
from deepgram import DeepgramClient
from dotenv import load_dotenv


# Third-Party Imports (Django)
from django.core.cache import cache
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from drf_spectacular_websocket.decorators import extend_ws_schema
from deepgram import AsyncDeepgramClient
from deepgram.core.events import EventType

#from deepgram.extensions.types.sockets import ListenV2SocketClientResponse

load_dotenv()


logger = logging.getLogger('main')

RATE              = 16000
CHUNK_FRAMES      = 1280   # frames per 80ms chunk
CHUNK_BYTES       = 2560   # bytes per 80ms chunk: 1280 * 2
BBC_URL = "http://stream.live.vc.bbcmedia.co.uk/bbc_world_service"
MAX_QUEUE_DEPTH   = 500




# class Hear(object):
#     def __init__(self,device=None,startStreaming=True):
#         logger.info("Initializing ...")
#         self.chunk = CHUNK_FRAMES
#         self.rate = RATE
#         self.p = pyaudio.PyAudio()
#         if startStreaming:
#             self.stream_start()

#     def stream_read(self):
#         raw  = self.stream.read(self.chunk, exception_on_overflow=False)
#         data = np.frombuffer(raw,dtype=np.int16)
#         return raw,data
    
#     def stream_start(self):
#         print("Starrting the mic")
#         self.stream=self.p.open(
#             format=pyaudio.paInt16,
#             channels=1,
#             rate=self.rate,
#             input=True,
#             frames_per_buffer=self.chunk,
#             #input_device_index=4,
#         )
        
#     def stream_stop(self):
#         if 'stream' in locals():
#             self.stream.stop_stream()
#             self.stream.close()

#     def close(self):
#         self.stream_stop()
#         self.p.terminate()

#=============================================================================
# 1. Audio Consumer
class AudioConsumer(AsyncWebsocketConsumer):
    hear = Hear()
    transcript = ""
    #-----------------------------------------
    # 1.1 Audio Consumer connecting
    async def connect(self):
        self.room_name = "TTS"
        self.room_group_name = "ttspipeline"
        await self.channel_layer.group_add(self.room_group_name, self.channel_name)
        await self.accept()
        #-----------------------------------------
         # 1.3 Intiated the audio queue
        self.audio_queue = asyncio.Queue(maxsize=MAX_QUEUE_DEPTH)
        self.chunks_sent = 0     # Chunks forwarded to Deepgram
        self.chunks_dropped = 0     # Chunks dropped (silence or backpressure)
        self.bbc_task = None  # Handle for BBC streaming task
        self.dg_task = None
        self.mic_task = None
        logger.info(f"User joined group: {self.room_group_name}")
        print(f"User joined group: {self.room_group_name}")
        
    async def receive(self, text_data=None, bytes_data=None):

        if text_data:
            try:
                data = json.loads(text_data)
                mode= data.get('mode', '')
                
                if mode == 'start_news':
                    logger.info("BBC stream command received.")
                    #-----------------------------------------
                    # 1.4 Starting BBC STREAM
                    self.bbc_task = asyncio.create_task(self.stream_bbc())
                    self.dg_task = asyncio.create_task(FluxService.deepgram_processor(ws=self))
                elif mode == 'stop_news':
                    if self.bbc_task and not self.bbc_task.done():
                        self.bbc_task.cancel()
                    if self.dg_task:
                        self.dg_task.cancel()
                elif mode == 'start_mic':
                    logger.info("Starting Device mic")
                    logger.info("step2 starting mic task")
                    self.mic_task = asyncio.create_task(self.stream_mic())
                    logger.info("step1 starting deepgrm task")
                    self.dg_task = asyncio.create_task(FluxService.deepgram_processor(ws=self))
                    
                    
                elif mode == 'stop_mic':
                    logger.info("stopping the mic stream")
                    if self.mic_task:
                        try:
                            self.mic_task.cancel()
                            print("done")
                            
                        except Exception as e:
                            print(e)
                    if self.dg_task:
                        self.dg_task.cancel()
                    await self.hear.close()
                    print("stopped mic service")
                else:
                    logger.warning(f" Unknown command: {mode}")
            except Exception as e:
                print(f"Caught: {e}")

    async def stream_mic(self):
        try:
            print(self.dg_task)
            logger.info("step 2.1 ")
            logger.info("===In mic stream,stream starting===")
            
            async for chunk in self.hear.stream_chunk(ws=self):
                try:
                     logger.info("********************************")
                    # logger.info("Inside the mic task loop")
                    # logger.info(f"queue_size= {self.audio_queue.qsize()}")
                    # self.audio_queue.put_nowait(chunk)
                    # self.chunks_sent += 1
                    # logger.info(f"queue_size= {self.audio_queue.qsize()}")
                    # logger.info("********************************")
                    # # asyncio.sleep(1)
                    # # print(self.dg_task)
                    # #print("done")
                except asyncio.QueueFull:
                    self.audio_queue.get_nowait()
                    self.audio_queue.put_nowait(chunk)
            logger.info("loop ended")
        except Exception as e:
            print(f"Caught: {e}")
            logger.error(f"MIc Stream error: {e}")

                
    async def stream_bbc(self):
        # while True:
        #     print("bbc task")
        #     await asyncio.sleep(1)
        try:
            logger.info(f"====IN stream_bbc(),stream starting === ")
            print("starting your stream")
            async for chunk in StreamingService.stream_chunks(BBC_URL):
                #The async for expression is used to traverse an asynchronous iterator.
                #It is an asynchronous for loop statement.
                try:
                    #-----------------------------------------
                     # 1.5 Adding the captured chunks to queue
                    self.audio_queue.put_nowait(chunk)
                    self.chunks_sent += 1
                    # print("stuck")
                except asyncio.QueueFull:
                    self.audio_queue.get_nowait()
                    self.audio_queue.put_nowait(chunk)
        except asyncio.CancelledError:
            logger.info("BBC Stream task cancelled.")
        except Exception as e:
            print(f"Caught: {e}")
            logger.error(f"Stream error: {e}")

    async def disconnect(self, close_code):
        logger.info(f"[DISCONNECT] Code: {close_code}")
        print(f"[DISCONNECT] Code: {close_code}")
        # Cancel BBC task if running
        if self.bbc_task and not self.bbc_task.done():
            self.bbc_task.cancel()
        if self.mic_task and not self.mic_task.done():
            self.mic_task.cancel()
        await self.audio_queue.put(None)
        if hasattr(self, 'dg_task'):
            self.dg_task.cancel()
        await self.channel_layer.group_discard(self.room_group_name, self.channel_name)



