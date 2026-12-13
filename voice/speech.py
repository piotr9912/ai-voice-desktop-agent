import hashlib
import os
import threading
from pathlib import Path
from urllib.request import urlopen

PATH = Path(__file__).resolve().parents[1] / ".models" / "ggml-base-q5_1.bin"
URL = "https://huggingface.co/ggerganov/whisper.cpp/resolve/5359861c739e955e79d9a303bcbc70fb988958b1/ggml-base-q5_1.bin"
SHA = "422f1ae452ade6f30a004d7e5c6a43195e4433bc370bf23fac9cc591f01a8898"
lock = threading.Lock()
model = None


def valid():
    return PATH.is_file() and hashlib.sha256(PATH.read_bytes()).hexdigest() == SHA


def setup():
    if valid():
        return
    PATH.parent.mkdir(exist_ok=True)
    print("Pobieranie Whisper (60 MB)...", flush=True)
    with urlopen(URL, timeout=120) as r:
        data = r.read(60_000_000)
    if hashlib.sha256(data).hexdigest() != SHA:
        raise ValueError("Invalid Whisper checksum")
    tmp = PATH.with_suffix(".part")
    tmp.write_bytes(data)
    tmp.replace(PATH)


def transcribe(raw):
    global model
    import numpy as np
    from pywhispercpp.model import Model

    if not 9600 <= len(raw) <= 640000 or len(raw) % 2:
        raise ValueError("Nagranie powinno trwać od 0,3 do 20 sekund.")
    audio = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
    if np.max(np.abs(audio)) < 0.008:
        raise ValueError("Nagranie jest za ciche.")
    with lock:
        if model is None:
            if not valid():
                raise ValueError("Uruchom instalację modelu Whisper.")
            model = Model(
                str(PATH),
                language="pl",
                initial_prompt="Przygotuj raport z dzisiejszych transakcji. Podsumuj dokument PDF. Otwórz Visual Studio Code. Znajdź ostatni raport. Przeanalizuj arkusz Excel.",
                n_threads=4,
                print_progress=False,
                print_realtime=False,
                no_context=True,
                redirect_whispercpp_logs_to=os.devnull,
            )
        return " ".join(x.text.strip() for x in model.transcribe(audio)).strip()


if __name__ == "__main__":
    setup()
