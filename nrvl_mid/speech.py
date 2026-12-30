"""Audio and video to text on this computer: the system decodes the sound, whisper.cpp reads it."""
import asyncio
import hashlib
import os
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy

from nrvl_mid import update
from nrvl_mid.jobs import Stopped, check

# A fixed revision and hash: the file cannot change under us.
MODEL_URL = ("https://huggingface.co/ggerganov/whisper.cpp/resolve/"
             "5359861c739e955e79d9a303bcbc70fb988958b1/ggml-base.bin")
MODEL_SHA256 = "60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe"
MODEL_SIZE = 147_951_465
_model = None


def model_path():
    if sys.platform == "win32":  # local, not roaming: the file is large
        home = Path(os.environ.get("LOCALAPPDATA", ""))
    else:
        home = Path.home() / "Library/Application Support"
    return home / "NRVL MID" / "models" / "ggml-base.bin"


def have_model():
    path = model_path()
    return path.is_file() and path.stat().st_size == MODEL_SIZE


def download_model(cancel=None, progress=None, url=MODEL_URL, size=MODEL_SIZE, sha256=MODEL_SHA256):
    target = model_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_suffix(".part")
    digest, done, shown = hashlib.sha256(), 0, -1
    try:
        with update._open(url) as response, open(part, "wb") as f:
            while chunk := response.read(256 * 1024):
                check(cancel)
                done += len(chunk)
                if done > size:
                    break
                digest.update(chunk)
                f.write(chunk)
                if progress and (percent := done * 100 // size) != shown:
                    progress(shown := percent)
        if done != size or digest.hexdigest() != sha256:
            raise ValueError("the speech model download is damaged")
        part.replace(target)
    finally:
        part.unlink(missing_ok=True)


def _decode_windows(source, folder):
    from winrt.windows.media.mediaproperties import AudioEncodingProperties, AudioEncodingQuality, MediaEncodingProfile
    from winrt.windows.media.transcoding import MediaTranscoder
    from winrt.windows.storage import StorageFile, StorageFolder

    async def transcode():
        sound = await StorageFile.get_file_from_path_async(str(source))
        out = await (await StorageFolder.get_folder_from_path_async(str(folder))).create_file_async("audio.wav")
        profile = MediaEncodingProfile.create_wav(AudioEncodingQuality.LOW)
        profile.audio = AudioEncodingProperties.create_pcm(16000, 1, 16)
        job = await MediaTranscoder().prepare_file_transcode_async(sound, out, profile)
        if not job.can_transcode:
            raise ValueError("Windows cannot decode this file")
        await job.transcode_async()

    asyncio.run(transcode())


def decode(source):
    """16 kHz mono samples of the file's sound."""
    with tempfile.TemporaryDirectory(prefix="nrvl-mid-") as folder:
        out = Path(folder) / "audio.wav"
        if sys.platform == "win32":
            _decode_windows(Path(source).resolve(), Path(folder).resolve())
        else:
            subprocess.run(["afconvert", Path(source).resolve(), out, "-f", "WAVE", "-d", "LEI16@16000", "-c", "1"],
                           check=True, capture_output=True)
        with wave.open(str(out)) as sound:
            frames = sound.readframes(sound.getnframes())
    return numpy.frombuffer(frames, dtype=numpy.int16).astype(numpy.float32) / 32768


def transcribe(source, cancel=None, progress=None):
    """One "[mm:ss] words" line per phrase."""
    global _model
    # whisper.cpp aborts when the app quits while the graphics memory is still "resident" (a macOS crash dialog).
    os.environ["GGML_METAL_NO_RESIDENCY"] = "1"
    from pywhispercpp.model import Model

    check(cancel)
    samples = decode(source)
    _model = _model or Model(str(model_path()), language="auto",
                             n_threads=min(8, os.cpu_count() or 4), print_progress=False, print_realtime=False)
    length = max(len(samples) // 160, 1)  # in hundredths of a second, like segment times

    def heard(segment):
        if progress:
            progress(f"Listening… {min(99, segment.t1 * 100 // length)}%")

    segments = _model.transcribe(samples, new_segment_callback=heard,
                                 abort_callback=cancel.is_set if cancel else None)
    if cancel and cancel.is_set():
        raise Stopped
    return "\n\n".join(f"[{s.t0 // 6000:02}:{s.t0 // 100 % 60:02}] {s.text.strip()}" for s in segments
                       if s.text.strip() not in ("", "[BLANK_AUDIO]"))
