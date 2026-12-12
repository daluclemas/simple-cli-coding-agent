from pathlib import Path

PRACTICE_FOLDER = (Path(__file__).resolve().parent / "practice").resolve()


def read_file(filename):

  file_path = (PRACTICE_FOLDER / filename).resolve()

  if not file_path.is_relative_to(PRACTICE_FOLDER):
    return None

  if file_path.suffix != ".py":
    return None

  if not file_path.is_file():
    return None

  if file_path.stat().st_size > 10000:
    return None

  try:
    return file_path.read_text(encoding="utf-8")
  except (OSError, UnicodeError):
    return None
