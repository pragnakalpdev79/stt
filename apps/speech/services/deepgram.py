from dotenv import load_dotenv
import os
import asyncio
import logging



logger = logging.getLogger('main')

from deepgram import AsyncDeepgramClient
from deepgram.core.events import EventType

RATE              = 16000
CHUNK_FRAMES      = 1280   # frames per 80ms chunk
CHUNK_BYTES       = 2560   # bytes per 80ms chunk: 1280 * 2
BBC_URL = "http://stream.live.vc.bbcmedia.co.uk/bbc_world_service"
MAX_QUEUE_DEPTH   = 50 


class FluxService:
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

                connection.on(EventType.OPEN,testing(None))
                connection.on(EventType.MESSAGE, self.on_message())
                connection.on(EventType.ERROR,   self.on_error)

                logger.info("Deepgram Flux connection established.")

                print("Deepgram Flux connection established.")
                print(dir(connection.on))
                print(connection.on)
                # while True:
                #     print("waiting for chunk")
                #     chunk = await self.audio_queue.get() 
                #     #-----------------------------------------
                #      # 1.5 This awaits the chunk and then sends it to deepgram
                #     #print(chunk[0])
                #     if chunk is None:
                #         break
                #     #print("chunk rec",chunk[0])
                    
                #     await connection._send(chunk)
                #     self.audio_queue.task_done()


        except asyncio.CancelledError:
            logger.info("Processor task cancelled.")
            print(" Processor task cancelled.")

        except Exception as e:
            logger.error(f"DG Error: {e}")
            print(f"DG Error: {e}")

