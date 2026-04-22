from dotenv import load_dotenv
import os
import asyncio
import wave
import pyaudio
import logging



logger = logging.getLogger('main')

FORMAT            = pyaudio.paInt16   # 16-bit signed integer
CHANNELS          = 1                 # Mono
RATE              = 16000             # 16000 Hz sample rate
CHUNK_FRAMES      = 1280   # 80ms of frames
CHUNK_BYTES       = 2560              # CHUNK_FRAMES * 2 bytes per sample
URL = "ws://127.0.0.1:8000/ws/speech/"
BBC_URL = "http://stream.live.vc.bbcmedia.co.uk/bbc_world_service"
#=============================================================================
# 1. Streaming Service
class StreamingService:

   @staticmethod
   async def stream_chunks(url: str):
        ffmpeg_cmd = [
            'ffmpeg',
            '-i',         url,       # Input: live stream URL
            '-f',         's16le',   # Signed 16-bit Little-Endian PCM
            '-ar',        '16000',   # Sample rate:- 16kHz 
            '-ac',        '1',       # Channes:- mono
            '-loglevel',  'quiet',   # Suppress FFmpeg's terminal spam
            '-'                    
        ]
        process = None
        try:
            process = await asyncio.create_subprocess_exec(
                *ffmpeg_cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,  
            )
            print("============== StreamingServic  Streaming chunks ...===========")
            logger.info("FFmpeg pipe opened successfully.")
            while True:
                # Reading exactly 2560 bytes = 80ms of audio
                chunk = await process.stdout.read(CHUNK_BYTES)
                if not chunk:
                    logger.warning("============== StreamingService FFmpeg stdout empty. Stream ended.==============")
                    break
                #print(chunk)
                yield chunk
        except asyncio.CancelledError:
            logger.info("==============  Generator cancelled.============== ")
        except Exception as e:
            print(f"Caught: {e}")
            logger.error(f"============== Error while streaming from bbc: {e} ============== ")
        finally:
            if process:
                process.terminate()
                logger.info("==============  FFmpeg process success ============== ")

