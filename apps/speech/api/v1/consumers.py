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


load_dotenv()


logger = logging.getLogger('main')

BBC_URL = "http://stream.live.vc.bbcmedia.co.uk/bbc_world_service"
MAX_QUEUE_DEPTH   = 500


#=============================================================================
# 1. Audio Consumer
class AudioConsumer(AsyncWebsocketConsumer):
    hear = Hear()

    async def connect(self):
        self.room_name = "TTS"
        self.room_group_name = "ttspipeline"
        await self.channel_layer.group_add(self.room_group_name, self.channel_name)
        self.audio_queue = asyncio.Queue(maxsize=MAX_QUEUE_DEPTH)
        self.chunks_sent = 0     
        self.chunks_dropped = 0    
        self.bbc_task = None  
        self.dg_task = None
        self.mic_task = None
        await self.accept()
        logger.info(f"User joined group: {self.room_group_name}")
        
    async def receive(self, text_data=None, bytes_data=None):

        if text_data:
            try:
                data = json.loads(text_data)
                mode= data.get('mode', '')
                
                if mode == 'start_news':
                    self.bbc_task = asyncio.create_task(self.stream_bbc())
                    self.dg_task = asyncio.create_task(FluxService.deepgram_processor(ws=self))

                elif mode == 'stop_news':
                    if self.bbc_task and not self.bbc_task.done():
                        self.bbc_task.cancel()
                    if self.dg_task:
                        self.dg_task.cancel()

                elif mode == 'start_mic':
                    self.mic_task = asyncio.create_task(self.hear.mic_stream())
                    self.dg_task = asyncio.create_task(FluxService.deepgram_processor(ws=self))
                      
                elif mode == 'stop_mic':
                    if self.mic_task:
                        try:
                            self.mic_task.cancel()
                        except Exception as e:
                            print(e)

                    if self.dg_task:
                        self.dg_task.cancel()
                    await self.hear.close()
                    print("stopped mic service")

                else:
                    print(f" Unknown command: {data}")
                    logger.warning(f" Unknown command: {mode}")

            except Exception as e:
                print(f"Caught: {e}")

    # async def stream_mic(self):
    #     try:
    #         async for chunk in self.hear.stream_chunk(ws=self):
    #             logger.info("loop ended")
    #     except Exception as e:
    #         print(f"Caught: {e}")
    #         logger.error(f"MIc Stream error: {e}")

                
    async def stream_bbc(self):
        try:
            logger.info(f"====IN stream_bbc(),stream starting === ")

            async for chunk in StreamingService.stream_chunks(BBC_URL):
                try:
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

    async def disconnect(self, close_code):
        logger.info(f"[DISCONNECT] Code: {close_code}")
        print(f"[DISCONNECT] Code: {close_code}")

        if self.bbc_task and not self.bbc_task.done():
            self.bbc_task.cancel()

        if self.mic_task and not self.mic_task.done():
            self.mic_task.cancel()

        await self.audio_queue.put(None)

        if hasattr(self, 'dg_task'):
            self.dg_task.cancel()

        await self.channel_layer.group_discard(self.room_group_name, self.channel_name)



