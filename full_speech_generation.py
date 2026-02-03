import pyaudio
import os
import base64
import threading
import time
import dashscope  # DashScope Python SDK version must be 1.23.9 or higher
from dashscope.audio.qwen_tts_realtime import QwenTtsRealtime, QwenTtsRealtimeCallback, AudioFormat

# ======= Constant configuration =======
TEXT_TO_SYNTHESIZE = [
    "Welcome to this 5-minute guided meditation, where you'll unwind and let go of stress and fatigue. Get comfortable, either sitting or lying down, with your back supported. Close your eyes and take a deep breath in through your nose, feeling the air fill your lungs. Hold it for a moment, and then exhale slowly through your mouth, allowing any tension to release. Imagine yourself standing at the edge of a serene beach, feeling the warm sand beneath your feet. Notice the sensation of the wind whispering through the palm trees, carrying the gentle sound of the waves in the distance. With each breath, feel your body relax, allowing the stresses of the day to drift away like the receding tide. Visualize a brilliant light beginning to emanate from the crown of your head, slowly descending through your body, soothing any areas of tension or discomfort. As it flows, imagine any worries or concerns dissolving like sand castles in the ocean. Envision a peaceful island in the distance, where you can let go of all responsibilities and simply be. Feel yourself transported to this idyllic haven, surrounded by the soothing sounds of nature. Stay here for a moment, breathing deeply, and allow yourself to fully relax. When you're ready, slowly return to your day, carrying the serenity and calmness with you. Remember, you can return to this peaceful island anytime you need to unwind. Take one final, deep breath in, and when you're ready, gently open your eyes, feeling refreshed and rejuvenated. Take your time, and remain in this peaceful state as long as you need, letting go of any remaining tension or stress."
]

def init_dashscope_api_key():
    """
    Initialize the DashScope SDK API key.
    """
    # API keys differ between the Singapore and Beijing regions. Get an API key: https://www.alibabacloud.com/help/zh/model-studio/get-api-key
    # If you haven't set an environment variable, replace the following line with: dashscope.api_key = "sk-xxx"
    dashscope.api_key = os.getenv("DASHSCOPE_API_KEY")
    

# ======= Callback class =======
class MyCallback(QwenTtsRealtimeCallback):
    """
    Custom TTS streaming callback.
    """
    def __init__(self):
        self.complete_event = threading.Event()
        self._player = pyaudio.PyAudio()
        self._stream = self._player.open(
            format=pyaudio.paInt16, channels=1, rate=24000, output=True
        )
        
        self.pcm_file = open("output_24k.pcm", "wb")

    def on_open(self) -> None:
        print('[TTS] Connection established')

    def on_close(self, close_status_code, close_msg) -> None:
        self._stream.stop_stream()
        self._stream.close()
        self._player.terminate()
        self.pcm_file.close()
        print(f'[TTS] Connection closed. Code={close_status_code}, msg={close_msg}')

    def on_event(self, response: dict) -> None:
        try:
            event_type = response.get('type', '')
            if event_type == 'session.created':
                print(f'[TTS] Session started: {response["session"]["id"]}')
            elif event_type == 'response.audio.delta':
                audio_data = base64.b64decode(response['delta'])
                self.pcm_file.write(audio_data)
                self._stream.write(audio_data)
            elif event_type == 'response.done':
                print(f'[TTS] Response completed. Response ID: {qwen_tts_realtime.get_last_response_id()}')
            elif event_type == 'session.finished':
                print('[TTS] Session ended')
                self.complete_event.set()
        except Exception as e:
            print(f'[Error] Callback event processing error: {e}')

    def wait_for_finished(self):
        self.complete_event.wait()

# ======= Main execution logic =======
if __name__ == '__main__':
    init_dashscope_api_key()
    print('[System] Initializing Qwen TTS Realtime...')

    callback = MyCallback()
    qwen_tts_realtime = QwenTtsRealtime(
        # Use the same model for voice design and speech synthesis
        model="qwen3-tts-vd-realtime-2026-01-15",
        callback=callback,
        # URL for the Singapore region. For the Beijing region, use: wss://dashscope.aliyuncs.com/api-ws/v1/realtime
        url='wss://dashscope-intl.aliyuncs.com/api-ws/v1/realtime'
    )
    qwen_tts_realtime.connect()
    
    qwen_tts_realtime.update_session(
        voice="qwen-tts-vd-announcer-voice-20260203172002754-dc37", # Replace the voice parameter with your custom voice from voice design
        response_format=AudioFormat.PCM_24000HZ_MONO_16BIT,
        mode='server_commit'
    )

    for text_chunk in TEXT_TO_SYNTHESIZE:
        print(f'[Sending text]: {text_chunk}')
        qwen_tts_realtime.append_text(text_chunk)
        time.sleep(0.1)

    qwen_tts_realtime.finish()
    callback.wait_for_finished()

    print(f'[Metric] session_id={qwen_tts_realtime.get_session_id()}, '
          f'first_audio_delay={qwen_tts_realtime.get_first_audio_delay()}s')