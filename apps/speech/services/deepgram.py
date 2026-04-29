from dotenv import load_dotenv
import os
import asyncio
import logging
import time
from matplotlib import pyplot as plt
from matplotlib.animation import FuncAnimation
import numpy as np


logger = logging.getLogger('main')

from deepgram import AsyncDeepgramClient
from deepgram.core.events import EventType
from deepgram.listen.v2.types import (
    ListenV2Connected,
    ListenV2TurnInfo,
    ListenV2FatalError,
)
from typing import Union

ListenV2Response = Union[ListenV2Connected, ListenV2TurnInfo, ListenV2FatalError]


RATE              = 16000
CHUNK_FRAMES      = 1280   # frames per 80ms chunk
CHUNK_BYTES       = 2560   # bytes per 80ms chunk: 1280 * 2
BBC_URL = "http://stream.live.vc.bbcmedia.co.uk/bbc_world_service"
MAX_QUEUE_DEPTH   = 50 

#=============================================================================
# Terminal Colors
class Colors:
   GREEN  = '\033[92m'   # 0.90-1.00 confidence
   YELLOW = '\033[93m'   # 0.70-0.90 confidence
   ORANGE = '\033[91m'   # 0.50-0.70 confidence
   RED    = '\033[31m'   # <=0.50 confidence
   CYAN   = '\033[96m'
   RESET  = '\033[0m'
def get_confidence_color(confidence: float) -> str:
   if confidence >= 0.90:   return Colors.GREEN
   elif confidence >= 0.70: return Colors.YELLOW
   elif confidence >= 0.50: return Colors.ORANGE
   else:                    return Colors.RED

load_dotenv()

class FluxService:
#=========================================================================
# Deepgram Flux Processor
#=========================================================================
    # #-----------------------------------------
    # # 1.2 Intiating deepgram connection and waiting for chunks from the queue
    async def deepgram_processor(ws):
        logger.info("step1.1 in the deepgram task function")
        # while True:
        #     logger.info("=======================================")
        #     #print("dg task")
        #     logger.info(f"queue_size= {ws.audio_queue.qsize()}")
        #     logger.info("waiting for chunk from mic to be added in queue")
        #     chunk = await ws.audio_queue.get()
        #     logger.info(f"queue_size= {ws.audio_queue.qsize()}")
        #     logger.info("=======================================")
        #     # asyncio.sleep(1)
        #     # if chunk:    
        #     #     print(chunk)
        try:
            client  = AsyncDeepgramClient(api_key=os.getenv('DEEPGRAM_API_KEY'))
            options = {
                "model":       "flux-general-en",
                "encoding":    "linear16",
                "sample_rate": RATE,
                "eot_threshold": 0.7,
            }
            ws.done = asyncio.Event()

            async with client.listen.v2.connect(**options) as connection:
                connection.on(EventType.MESSAGE,FluxService.on_message)
                connection.on(EventType.ERROR,   FluxService.on_error)

                listen_task = asyncio.create_task(connection.start_listening())

                # fig,ax = plt.subplots()
                # x = np.arange(0,1*CHUNK_FRAMES,1)
                # line, = ax.plot(x,np.zeros(CHUNK_FRAMES),lw=2)
                # ax.set_ylim([-4000,4000])
                # ax.set_xlim(0,CHUNK_FRAMES)

                # plt.ion()
                # plt.show(block=False)


                logger.info("Deepgram Flux connection established.")

                print("Deepgram Flux connection established.")
                #asyncio.sleep(2)
                while True:

                    chunk = await ws.audio_queue.get()
                    #print(type(chunk))
                     # 1.5 This awaits the chunk and then sends it to deepgram
                    if chunk is None:
                        print("breaking")
                        break
                    # if chunk:
                    #     print("got the chunk",chunk[0:10]) 
                    #print("sending chunk to deepgram")
                    
                    audio_data = np.frombuffer(chunk,dtype=np.int16)
                    #print(audio_data)
                    # line.set_ydata(audio_data)
                    # fig.canvas.draw_idle()
                    # fig.canvas.flush_events()

                    #print("sending the chunk")
                    await connection.send_media(chunk)
                    #print("chunk sent")
                    # await asyncio.sleep(0)
                    ws.audio_queue.task_done()
                listen_task.cancel()


        except asyncio.CancelledError:
            logger.info("Processor task cancelled.")
            print(" Processor task cancelled.")

        except Exception as e:
            logger.error(f"DG Error: {e}")
            print(f"DG Error: {e}")
#    #=========================================================================
#    # Deepgram Event Callbacks
#    #=========================================================================
    async def on_message(message: ListenV2Response) -> None:
        #print("received")
        msg_type = getattr(message,"type",'Unknown')
        #print(f"\033[2J Recieved {msg_type} event ")       
        sentence = getattr(message,'transcript',None)
        seq = getattr(message,'sequence_id',None)
        ti = getattr(message,'turn_index',None)
        rid = getattr(message,'request_id',None)
        words = getattr(message,'words',[])
        print("\033[2J")
        for i in words:
            color = get_confidence_color(i.get('confidence'))
            word = i.get('word')
            print(f"{color} {word} {Colors.RESET}",end='')
        #print(message)
        print("\n")
        #asyncio.sleep(5)

    async def on_error(error, **kwargs):
        print(f"DG Error: {error}")
        logger.error(f"DG Error event: {error}")