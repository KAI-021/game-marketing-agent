import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import video


class BlankTimeline(unittest.TestCase):
    def test_optional_audio(self):
        rows = [dict(scene=i, order=i, seconds=10, start=0, asset="clip",
                     narration=line, subtitle=sub)
                for i, (line, sub) in enumerate([(None, "Watch closely."), (" ", ""), ("Hello.", "")], 1)]
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            video.ffmpeg(["-f","lavfi","-i","color=blue:s=320x180:d=10","-f","lavfi","-i",
                          "sine=frequency=440:duration=10","clip.mp4"], folder)
            video.ffmpeg(["-f","lavfi","-i","sine=frequency=880:duration=1","tone.wav"], folder)
            tone = (folder / "tone.wav").read_bytes()
            with patch.object(video, "ai_provider", return_value=("test", "")), patch.object(
                    video, "speech", return_value=tone) as speech, patch.object(
                    video, "caption", wraps=video.caption) as caption:
                result = video.render(rows, {"clip": (folder / "clip.mp4").read_bytes()}, background_music=tone)
                speech.assert_called_once_with("Hello.", "shimmer")
                self.assertEqual([c.args[0] for c in caption.call_args_list], ["", "", "Hello."])
                self.assertEqual([c.args[4] for c in caption.call_args_list], ["Watch closely.", "", ""])
                self.assertTrue(result)
            (folder / "out.mp4").write_bytes(result)
            from PIL import Image
            for when, yellow, white in [(0.3, True, False), (12, False, False), (20.3, False, True)]:
                video.ffmpeg(["-ss", str(when), "-i", "out.mp4", "-frames:v", "1", "frame.png"], folder)
                with Image.open(folder / "frame.png") as frame:
                    top = frame.crop((0, 100, 1280, 180))
                    bottom = frame.crop((0, 550, 1280, 720))
                    self.assertEqual(top.getextrema()[0][1] > 180, yellow)
                    self.assertEqual(bottom.getextrema()[0][1] > 180, white)
            video.ffmpeg(["-i","out.mp4","-ar","8000","-ac","1","-f","s16le","audio.raw"], folder)
            data = (folder / "audio.raw").read_bytes()
            self.assertAlmostEqual(len(data)/16000, 30, delta=0.25)
            import math, struct
            samples = struct.unpack_from("<8000h", data, 16000*12)
            for freq in (440, 880):
                power = sum(x*math.sin(i*math.tau*freq/8000) for i,x in enumerate(samples))**2
                power += sum(x*math.cos(i*math.tau*freq/8000) for i,x in enumerate(samples))**2
                self.assertGreater(power, 1e9)
