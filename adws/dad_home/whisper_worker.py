"""Runs under the transcription venv only: print the words in one audio file. `--download` just fetches the model."""
import sys

from faster_whisper import WhisperModel


def main() -> int:
    model = WhisperModel(sys.argv[1], device="cpu", compute_type="int8")
    if sys.argv[2] == "--download":
        return 0
    segments, _ = model.transcribe(sys.argv[2], language="en", vad_filter=True)
    print(" ".join(s.text.strip() for s in segments))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
